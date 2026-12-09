#requires -Version 5.1
<#
    Obtener_hardware.ps1
    Recolector bruto de hardware para HWiNFO Analyzer.
    Genera Hardware_Raw.json sin realizar diagnóstico ni recomendaciones.
#>

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$OutputFile = Join-Path $PSScriptRoot 'Hardware_Raw.json'
$errors = New-Object System.Collections.ArrayList

function Add-Error {
    param(
        [Parameter(Mandatory=$true)][string]$Section,
        [Parameter(Mandatory=$true)][string]$Message
    )
    [void]$errors.Add(
        [PSCustomObject]@{
            section = $Section
            message = $Message
        }
    )
}

function Invoke-CimCollection {
    param(
        [Parameter(Mandatory=$true)][string]$Section,
        [Parameter(Mandatory=$true)][string]$ClassName,
        [string]$Namespace = 'root/cimv2'
    )
    try {
        return @(
            Get-CimInstance -Namespace $Namespace -ClassName $ClassName -ErrorAction Stop
        )
    }
    catch {
        Add-Error -Section $Section -Message $_.Exception.Message
        return @()
    }
}

function Convert-MegabytesToBytes {
    param([AllowNull()][object]$Value)
    if ($null -eq $Value) { return $null }
    $number = 0.0
    if (-not [double]::TryParse([string]$Value, [ref]$number)) { return $null }
    return [int64][math]::Round($number * 1MB)
}

function Parse-StorageProperty {
    param([object]$Value, [hashtable]$Map)
    if ($null -eq $Value) { return [ordered]@{ Raw = $null; Text = "UNKNOWN" } }
    $valStr = [string]$Value
    $valInt = 0
    if ([int]::TryParse($valStr, [ref]$valInt)) {
        $text = if ($Map.ContainsKey($valInt)) { $Map[$valInt] } else { "UNKNOWN" }
        return [ordered]@{ Raw = $valInt; Text = $text }
    }
    return [ordered]@{ Raw = $null; Text = $valStr }
}

# --- INTEGRACIÓN 1: FUNCIONALIDAD DE SANITIZACIÓN TÉRMICA ---
function Get-SanitizedTemperature {
    param([AllowNull()][object]$RawTemp)

    if ($null -eq $RawTemp) { return "INVALID_READING" }

    $number = 0.0
    if ([double]::TryParse([string]$RawTemp, [ref]$number)) {
        # Filtro de sanidad física: descarta lecturas imposibles (<20°C o >115°C)
        if ($number -lt 20 -or $number -gt 115) {
            return "INVALID_READING"
        }
        return [double]$number
    }

    return "INVALID_READING"
}

function Get-DxDiagDisplayInfo {
    $dxdiagExe = Join-Path $env:SystemRoot 'System32\dxdiag.exe'
    $xmlFile = Join-Path $env:TEMP ("HWiFO_Analyzer_DxDiag_{0}.xml" -f ([guid]::NewGuid().ToString('N')))

    if (-not (Test-Path -LiteralPath $dxdiagExe)) {
        Add-Error -Section 'dxdiag' -Message 'dxdiag.exe no está disponible.'
        return @()
    }

    $process = $null
    try {
        $arguments = "/x `"$xmlFile`""
        $process = Start-Process -FilePath $dxdiagExe -ArgumentList $arguments -PassThru -WindowStyle Hidden -ErrorAction Stop
        $finished = $process.WaitForExit(15000)

        if (-not $finished) {
            Add-Error -Section 'dxdiag' -Message 'DxDiag superó el tiempo máximo de espera (15 s).'
            try { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue } catch {}
            return @()
        }

        $deadline = (Get-Date).AddSeconds(2)
        while (-not (Test-Path -LiteralPath $xmlFile) -and (Get-Date) -lt $deadline) {
            Start-Sleep -Milliseconds 100
        }

        if (-not (Test-Path -LiteralPath $xmlFile)) {
            Add-Error -Section 'dxdiag' -Message 'DxDiag terminó pero no generó el archivo XML.'
            return @()
        }

        [xml]$xml = Get-Content -LiteralPath $xmlFile -Raw -ErrorAction Stop
        $nodes = @()
        if ($xml.DxDiag.DisplayDevices.DisplayDevice) {
            $nodes = @($xml.DxDiag.DisplayDevices.DisplayDevice)
        }

        $result = New-Object System.Collections.ArrayList
        foreach ($node in $nodes) {
            $dedicatedText = [string]$node.DedicatedMemory
            $sharedText = [string]$node.SharedMemory
            $displayText = [string]$node.DisplayMemory

            $dedicatedMb = if ($dedicatedText -match '([\d.,]+)\s*MB') { [double]($matches[1] -replace ',','') } else { $null }
            $sharedMb = if ($sharedText -match '([\d.,]+)\s*MB') { [double]($matches[1] -replace ',','') } else { $null }
            $displayMb = if ($displayText -match '([\d.,]+)\s*MB') { [double]($matches[1] -replace ',','') } else { $null }

            [void]$result.Add(
                [PSCustomObject]@{
                    CardName                  = [string]$node.CardName
                    Manufacturer              = [string]$node.Manufacturer
                    ChipType                  = [string]$node.ChipType
                    DedicatedVideoMemoryBytes = Convert-MegabytesToBytes $dedicatedMb
                    SharedVideoMemoryBytes    = Convert-MegabytesToBytes $sharedMb
                    DriverVersion             = [string]$node.DriverVersion
                    DriverDate                = [string]$node.DriverDate
                    DeviceID                  = [string]$node.DeviceID
                    VideoMemorySource         = 'DXDIAG'
                }
            )
        }
        return $result.ToArray()
    }
    catch {
        Add-Error -Section 'dxdiag' -Message $_.Exception.Message
        return @()
    }
    finally {
        if ($null -ne $process) { try { $process.Dispose() } catch {} }
        if (Test-Path -LiteralPath $xmlFile) { Remove-Item -LiteralPath $xmlFile -Force -ErrorAction SilentlyContinue }
    }
}

function Get-RegistryVramCandidate {
    param(
        [Parameter(Mandatory=$true)][string]$GpuName,
        [Parameter(Mandatory=$true)][int]$GpuCount
    )

    $bestBytes = $null
    if ($GpuCount -ne 1) {
        return $null
    }
    try {
        $deviceMap = Get-ItemProperty -Path 'HKLM:\HARDWARE\DEVICEMAP\VIDEO' -ErrorAction Stop
        foreach ($property in $deviceMap.PSObject.Properties) {
            if ($property.Name -notlike '\Device\Video*' -or -not ($property.Value -is [string])) { continue }
            $registryPath = $property.Value -replace '\\REGISTRY\\Machine\\', 'HKLM:\'
            if (-not (Test-Path -LiteralPath $registryPath)) { continue }
            $key = Get-ItemProperty -Path $registryPath -ErrorAction SilentlyContinue
            if ($null -eq $key) { continue }

            $raw = $null
            foreach ($candidate in @('HardwareInformation.MemorySize', 'HardwareInformation.AdapterRAMSize', 'HardwareInformation.MemorySizeBytes', 'qwMemorySize')) {
                if ($key.PSObject.Properties.Name -contains $candidate) {
                    $raw = $key.$candidate
                    if ($null -ne $raw) { break }
                }
            }
            if ($null -eq $raw) { continue }

            try {
                $bytes = if ($raw -is [byte[]]) {
                    if ($raw.Length -ge 8) { [BitConverter]::ToUInt64($raw, 0) } elseif ($raw.Length -ge 4) { [BitConverter]::ToUInt32($raw, 0) } else { 0 }
                } else { [int64]$raw }

                if ($bytes -gt 0 -and ($null -eq $bestBytes -or $bytes -gt $bestBytes)) {
                    $bestBytes = [uint64]$bytes
                }
            } catch { continue }
        }
    } catch { return $null }
    return $bestBytes
}

# ---------------------------------------------------------------------------
# RECOPILACIÓN DE DATOS (CIM / SMBIOS / STORAGE / NET)
# ---------------------------------------------------------------------------
$computerSystem        = Invoke-CimCollection 'computer_system' 'Win32_ComputerSystem'
$computerSystemProduct = Invoke-CimCollection 'computer_system_product' 'Win32_ComputerSystemProduct'
$operatingSystem       = Invoke-CimCollection 'operating_system' 'Win32_OperatingSystem'
$baseBoard             = Invoke-CimCollection 'base_board' 'Win32_BaseBoard'
$bios                  = Invoke-CimCollection 'bios' 'Win32_BIOS'
$processors            = Invoke-CimCollection 'cpu' 'Win32_Processor'
$memoryModules         = Invoke-CimCollection 'memory' 'Win32_PhysicalMemory'
$videoControllers      = Invoke-CimCollection 'gpu' 'Win32_VideoController'
$diskDrives            = Invoke-CimCollection 'disk_drives' 'Win32_DiskDrive'
$partitions            = Invoke-CimCollection 'partitions' 'Win32_DiskPartition'
$logicalDisks          = Invoke-CimCollection 'logical_disks' 'Win32_LogicalDisk'
$networkAdapters       = Invoke-CimCollection 'network_adapters' 'Win32_NetworkAdapter'
$audioDevices          = Invoke-CimCollection 'audio_devices' 'Win32_SoundDevice'
$monitorWmi            = Invoke-CimCollection 'monitors_wmi' 'WmiMonitorID' 'root/wmi'

try {
    $physicalDisks = @(Get-CimInstance -Namespace 'root/Microsoft/Windows/Storage' -ClassName 'MSFT_PhysicalDisk' -ErrorAction Stop)
} catch {
    Add-Error -Section 'physical_disks' -Message $_.Exception.Message
    $physicalDisks = @()
}

$pnpDevices = @()
try {
    if (Get-Command Get-PnpDevice -ErrorAction SilentlyContinue) {
        $pnpDevices = @(
            Get-PnpDevice -PresentOnly -ErrorAction Stop |
            Select-Object Status, Class, FriendlyName, InstanceId, Present, Manufacturer
        )
    } else {
        Add-Error -Section 'pnp_devices' -Message 'Get-PnpDevice no está disponible en este sistema.'
    }
} catch {
    Add-Error -Section 'pnp_devices' -Message $_.Exception.Message
}

$pnpConfigurationMap = @{}
try {
    Get-CimInstance -ClassName Win32_PnPEntity -ErrorAction Stop |
        ForEach-Object {
            if ($_.PNPDeviceID) {
                $pnpConfigurationMap[[string]$_.PNPDeviceID] = [int]$_.ConfigManagerErrorCode
            }
        }
}
catch {
    Add-Error -Section 'pnp_configuration' -Message $_.Exception.Message
}

# --- 2. SISTEMA / PLACA / SO ---
$systemData = [PSCustomObject]@{
    computer_system = @($computerSystem | ForEach-Object {
        [PSCustomObject]@{
            Manufacturer = $_.Manufacturer
            Model = $_.Model
            SystemType = $_.SystemType
            TotalPhysicalMemoryBytes = $_.TotalPhysicalMemory
            NumberOfLogicalProcessors = $_.NumberOfLogicalProcessors
            NumberOfProcessors = $_.NumberOfProcessors
        }
    })
    computer_system_product = @($computerSystemProduct | ForEach-Object {
        [PSCustomObject]@{
            Vendor = $_.Vendor
            Name = $_.Name
            Version = $_.Version
            SKUNumber = $_.SKUNumber
            IdentifyingNumber = $_.IdentifyingNumber
            UUID = $_.UUID
        }
    })
    operating_system = @($operatingSystem | ForEach-Object {
        [PSCustomObject]@{
            Caption = $_.Caption
            Version = $_.Version
            BuildNumber = $_.BuildNumber
            OSArchitecture = $_.OSArchitecture
            Manufacturer = $_.Manufacturer
        }
    })
    base_board = @($baseBoard | ForEach-Object {
        [PSCustomObject]@{
            Manufacturer = $_.Manufacturer
            Product = $_.Product
            Version = $_.Version
            SerialNumber = $_.SerialNumber
        }
    })
}

# --- 3. BIOS ---
$biosData = @($bios | ForEach-Object {
    [PSCustomObject]@{
        Manufacturer = $_.Manufacturer
        SMBIOSBIOSVersion = $_.SMBIOSBIOSVersion
        BIOSVersion = @($_.BIOSVersion)
        ReleaseDate = $_.ReleaseDate
        SerialNumber = $_.SerialNumber
        Version = $_.Version
    }
})

# --- 4. CPU ---
$cpuData = @($processors | ForEach-Object {
    [PSCustomObject]@{
        Name = $_.Name
        Description = $_.Description
        Manufacturer = $_.Manufacturer
        NumberOfCores = $_.NumberOfCores
        NumberOfLogicalProcessors = $_.NumberOfLogicalProcessors
        SMBIOSMaxSpeedMHz = $_.MaxClockSpeed
        SMBIOSCurrentSpeedMHz = $_.CurrentClockSpeed
        SocketDesignation = $_.SocketDesignation
        ProcessorId = $_.ProcessorId
        DeviceID = $_.DeviceID
        Family = $_.Family
        Stepping = $_.Stepping
        Revision = $_.Revision
        L2CacheSizeKB = $_.L2CacheSize
        L3CacheSizeKB = $_.L3CacheSize
        Architecture = $_.Architecture
        AddressWidth = $_.AddressWidth
        DataWidth = $_.DataWidth
    }
})

# --- 5. RAM ---
$memoryData = @($memoryModules | ForEach-Object {
    [PSCustomObject]@{
        DeviceLocator = $_.DeviceLocator
        BankLabel = $_.BankLabel
        Manufacturer = $_.Manufacturer
        PartNumber = $_.PartNumber
        SerialNumber = $_.SerialNumber
        CapacityBytes = $_.Capacity
        SpeedMTs = $_.Speed
        ConfiguredClockSpeedMTs = $_.ConfiguredClockSpeed
        SMBIOSMemoryType = $_.SMBIOSMemoryType
        FormFactor = $_.FormFactor
        DataWidth = $_.DataWidth
        TotalWidth = $_.TotalWidth
        MinVoltage = $_.MinVoltage
        MaxVoltage = $_.MaxVoltage
        ConfiguredVoltage = $_.ConfiguredVoltage
    }
})

# --- 6. GPU (CIM + DxDiag + Registry Fallback) ---
$dxdiagDisplay = Get-DxDiagDisplayInfo

# --- 6. GPU (CIM + DxDiag + Registry Fallback) ---
$gpuCount = @($videoControllers).Count
$gpuData = @($videoControllers | ForEach-Object {
    $gpuName = [string]$_.Name
    $dx = @($dxdiagDisplay | Where-Object { $_.CardName -and $_.CardName -eq $gpuName } | Select-Object -First 1)
    $registryVram = Get-RegistryVramCandidate -GpuName $gpuName -GpuCount $gpuCount

    $vramSource = 'UNRESOLVED'
    $dedicatedBytes = $null

    if ($dx.Count -gt 0 -and $null -ne $dx[0].DedicatedVideoMemoryBytes -and $dx[0].DedicatedVideoMemoryBytes -gt 0) {
        $dedicatedBytes = [uint64]$dx[0].DedicatedVideoMemoryBytes
        $vramSource = 'DXDIAG'
    }
    elseif ($null -ne $registryVram -and $registryVram -gt 0) {
        $dedicatedBytes = [uint64]$registryVram
        $vramSource = 'REGISTRY_VIDEO_DEVICE'
    }

    [PSCustomObject]@{
        Name = $_.Name
        Manufacturer = $_.AdapterCompatibility
        AdapterRAMRawBytes = $_.AdapterRAM
        AdapterRAMUsableForVram = $false
        DedicatedVideoMemoryBytes = $dedicatedBytes
        DedicatedVideoMemorySource = $vramSource
        VideoProcessor = $_.VideoProcessor
        DriverVersion = $_.DriverVersion
        DriverDate = $_.DriverDate
        PNPDeviceID = $_.PNPDeviceID
        DeviceID = $_.DeviceID
        VideoArchitecture = $_.VideoArchitecture
        VideoMemoryType = $_.VideoMemoryType
        CurrentHorizontalResolution = $_.CurrentHorizontalResolution
        CurrentVerticalResolution = $_.CurrentVerticalResolution
        CurrentRefreshRate = $_.CurrentRefreshRate
        InfFilename = $_.InfFilename
        InfSection = $_.InfSection
        InstalledDisplayDrivers = $_.InstalledDisplayDrivers
    }
})

# --- 7. ALMACENAMIENTO (Mapeado RAW/Texto blindado con @()) ---
$script:BusTypeMap      = @{ 0="Unknown"; 1="SCSI"; 2="ATAPI"; 3="ATA"; 4="1394"; 5="SSA"; 6="Fibre Channel"; 7="USB"; 8="RAID"; 9="iSCSI"; 10="SAS"; 11="SATA"; 12="SD"; 13="MMC"; 14="MAX"; 15="File Backed Virtual"; 16="Storage Spaces"; 17="NVMe" }
$script:MediaTypeMap    = @{ 0="Unspecified"; 3="HDD"; 4="SSD"; 5="SCM" }
$script:HealthStatusMap = @{ 0="Healthy"; 1="Warning"; 2="Unhealthy" }
$script:OperationalStatusMap = @{
    0="Unknown"; 1="Other"; 2="OK"; 3="Degraded"; 4="Stressed"; 5="PredictiveFailure"
    6="Error"; 7="NonRecoverableError"; 8="Starting"; 9="Stopping"; 10="Stopped"
    11="In Service"; 12="No Contact"; 13="Lost Communication"; 14="Aborted"
    15="Dormant"; 16="Supporting Entity in Error"; 17="Completed"
    18="Power Mode"; 19="Relocating"
}

# Relaciona volúmenes locales con sus discos mediante asociaciones CIM
# y la pareja documentada DiskPartition.DiskIndex / DiskDrive.Index.
$volumeMappingsData = @(foreach ($logicalDisk in @($logicalDisks)) {
    if ($null -eq $logicalDisk -or $logicalDisk.DriveType -notin @(2, 3)) {
        continue
    }

    $driveLetter = [string]$logicalDisk.DeviceID
    try {
        $associatedPartitions = @(
            Get-CimAssociatedInstance `
                -InputObject $logicalDisk `
                -Association 'Win32_LogicalDiskToPartition' `
                -ResultClassName 'Win32_DiskPartition' `
                -ErrorAction Stop
        )

        if ($associatedPartitions.Count -eq 0) {
            [PSCustomObject]@{
                DriveLetter = $driveLetter
                VolumeName = $logicalDisk.VolumeName
                FileSystem = $logicalDisk.FileSystem
                PartitionId = $null
                DiskIndex = $null
                DiskDriveDeviceID = $null
                DiskModel = $null
                DiskSerialNumber = $null
                MappingStatus = 'NO_RESUELTO'
                MappingReason = 'No se encontró una partición asociada.'
            }
            continue
        }

        foreach ($partition in $associatedPartitions) {
            $diskMatches = @(
                $diskDrives | Where-Object {
                    $_.Index -eq $partition.DiskIndex
                }
            )
            $disk = if ($diskMatches.Count -eq 1) {
                $diskMatches[0]
            } else {
                $null
            }
            $serial = if ($null -ne $disk -and $disk.SerialNumber) {
                ([string]$disk.SerialNumber).Trim()
            } else {
                $null
            }

            [PSCustomObject]@{
                DriveLetter = $driveLetter
                VolumeName = $logicalDisk.VolumeName
                FileSystem = $logicalDisk.FileSystem
                PartitionId = $partition.DeviceID
                DiskIndex = $partition.DiskIndex
                DiskDriveDeviceID = if ($null -ne $disk) { $disk.DeviceID } else { $null }
                DiskModel = if ($null -ne $disk) { ([string]$disk.Model).Trim() } else { $null }
                DiskSerialNumber = $serial
                MappingStatus = if ($null -ne $disk) { 'RESUELTO' } else { 'NO_RESUELTO' }
                MappingReason = if ($null -ne $disk) {
                    'Win32_DiskPartition.DiskIndex coincide de forma única con Win32_DiskDrive.Index.'
                } else {
                    'DiskIndex no identifica un único Win32_DiskDrive.Index.'
                }
            }
        }
    } catch {
        Add-Error -Section 'volume_mappings' -Message $_.Exception.Message
        [PSCustomObject]@{
            DriveLetter = $driveLetter
            VolumeName = $logicalDisk.VolumeName
            FileSystem = $logicalDisk.FileSystem
            PartitionId = $null
            DiskIndex = $null
            DiskDriveDeviceID = $null
            DiskModel = $null
            DiskSerialNumber = $null
            MappingStatus = 'NO_RESUELTO'
            MappingReason = 'Falló la consulta de asociaciones CIM.'
        }
    }
})

$physicalDiskData = @(foreach ($disk in $physicalDisks) {
    $bus    = Parse-StorageProperty -Value $disk.BusType -Map $script:BusTypeMap
    $media  = Parse-StorageProperty -Value $disk.MediaType -Map $script:MediaTypeMap
    $health = Parse-StorageProperty -Value $disk.HealthStatus -Map $script:HealthStatusMap
    $operational = @(foreach ($status in @($disk.OperationalStatus)) {
        $parsed = Parse-StorageProperty -Value $status -Map $script:OperationalStatusMap
        [PSCustomObject]@{ Raw = $parsed.Raw; Text = $parsed.Text }
    })

    $serial = $null
    if ($null -ne $disk.SerialNumber) {
        $serial = ([string]$disk.SerialNumber).Trim()
    }

    [PSCustomObject]@{
        DeviceId = $disk.DeviceId
        FriendlyName = $disk.FriendlyName
        SerialNumber = $serial
        FirmwareVersion = $disk.FirmwareVersion
        SizeBytes = $disk.Size
        BusTypeRaw = $bus.Raw
        BusType = $bus.Text
        MediaTypeRaw = $media.Raw
        MediaType = $media.Text
        HealthStatusRaw = $health.Raw
        HealthStatus = $health.Text
        OperationalStatusRaw = @($disk.OperationalStatus)
        OperationalStatus = @($operational)
        UsageRaw = $disk.Usage
    }
})

$diskDriveData = @($diskDrives | ForEach-Object {
    $serial = $null
    if ($null -ne $_.SerialNumber) {
        $serial = ([string]$_.SerialNumber).Trim()
    }

    [PSCustomObject]@{
        DeviceID = $_.DeviceID
        Model = $_.Model
        Manufacturer = $_.Manufacturer
        SerialNumber = $serial
        FirmwareRevision = $_.FirmwareRevision
        InterfaceType = $_.InterfaceType
        MediaType = $_.MediaType
        SizeBytes = $_.Size
        PNPDeviceID = $_.PNPDeviceID
        Status = $_.Status
        Partitions = $_.Partitions
        BytesPerSector = $_.BytesPerSector
        SectorsPerTrack = $_.SectorsPerTrack
        TracksPerCylinder = $_.TracksPerCylinder
    }
})

$partitionData = @($partitions | ForEach-Object {
    [PSCustomObject]@{
        DiskIndex = $_.DiskIndex
        Index = $_.Index
        Name = $_.Name
        Type = $_.Type
        BootPartition = $_.BootPartition
        PrimaryPartition = $_.PrimaryPartition
        StartingOffset = $_.StartingOffset
        SizeBytes = $_.Size
        BlockSize = $_.BlockSize
        NumberOfBlocks = $_.NumberOfBlocks
    }
})

$logicalDiskData = @($logicalDisks | ForEach-Object {
    [PSCustomObject]@{
        DeviceID = $_.DeviceID
        VolumeName = $_.VolumeName
        FileSystem = $_.FileSystem
        DriveType = $_.DriveType
        SizeBytes = $_.Size
        FreeSpaceBytes = $_.FreeSpace
        SerialNumber = $_.VolumeSerialNumber
    }
})

# --- 8. RED ---
$networkData = @($networkAdapters | ForEach-Object {
    $rawSpeed = $_.Speed
    $speedStatus = 'UNAVAILABLE'

    if ($null -ne $rawSpeed) {
        try {
            if ([uint64]$rawSpeed -eq [uint64][int64]::MaxValue) {
                $speedStatus = 'INVALID_SENTINEL'
            } else {
                $speedStatus = 'AVAILABLE'
            }
        } catch {
            $speedStatus = 'INVALID_VALUE'
        }
    }

    [PSCustomObject]@{
        Name = $_.Name
        Manufacturer = $_.Manufacturer
        AdapterType = $_.AdapterType
        MACAddress = $_.MACAddress
        SpeedBitsPerSecondRaw = $rawSpeed
        SpeedInterpretationAvailable = ($speedStatus -eq 'AVAILABLE')
        SpeedStatus = $speedStatus
        NetConnectionID = $_.NetConnectionID
        NetConnectionStatus = $_.NetConnectionStatus
        PhysicalAdapter = $_.PhysicalAdapter
        PNPDeviceID = $_.PNPDeviceID
        DeviceID = $_.DeviceID
        GUID = $_.GUID
    }
})

# --- 9. AUDIO / MONITORES ---
$audioData = @($audioDevices | ForEach-Object {
    [PSCustomObject]@{
        Name = $_.Name
        Manufacturer = $_.Manufacturer
        ProductName = $_.ProductName
        Status = $_.Status
        PNPDeviceID = $_.PNPDeviceID
        DeviceID = $_.DeviceID
    }
})

$monitorData = @($monitorWmi | ForEach-Object {
    $manufacturer = if ($_.ManufacturerName) {
        -join ($_.ManufacturerName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ })
    } else { $null }

    $userName = if ($_.UserFriendlyName) {
        -join ($_.UserFriendlyName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ })
    } else { $null }

    $serial = if ($_.SerialNumberID) {
        -join ($_.SerialNumberID | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ })
    } else { $null }

    [PSCustomObject]@{
        ManufacturerName = $manufacturer
        UserFriendlyName = $userName
        SerialNumberID = $serial
        InstanceName = $_.InstanceName
        Active = $_.Active
    }
})

# ---------------------------------------------------------------------------
# SALIDA Y CONSTRUCCIÓN FINAL DEL JSON
# ---------------------------------------------------------------------------
$result = [PSCustomObject]@{
    schema_version = '2.1'
    collected_at = (Get-Date).ToUniversalTime().ToString('o')
    source = 'WINDOWS'
    collection_methods = @('CIM', 'SMBIOS', 'PnP', 'DXDIAG', 'REGISTRY_VIDEO_DEVICE')
    data = [PSCustomObject]@{
        system           = $systemData
        bios             = $biosData
        cpu              = $cpuData
        memory           = $memoryData
        gpu              = $gpuData
        dxdiag_display   = $dxdiagDisplay
        disk_drives      = $diskDriveData
        physical_disks   = $physicalDiskData
        partitions       = $partitionData
        logical_disks    = $logicalDiskData
        volume_mappings  = $volumeMappingsData
        pnp_devices      = @($pnpDevices | ForEach-Object {
            $code = $null
            $id = [string]$_.InstanceId
            if ($pnpConfigurationMap.ContainsKey($id)) {
                $code = $pnpConfigurationMap[$id]
            }
            [PSCustomObject]@{
                Status = $_.Status
                Class = $_.Class
                FriendlyName = $_.FriendlyName
                InstanceId = $_.InstanceId
                Present = $_.Present
                Manufacturer = $_.Manufacturer
                ConfigManagerErrorCode = $code
            }
        })
        network_adapters = $networkData
        audio_devices    = $audioData
        monitors         = $monitorData
    }
    errors = @($errors)
}

try {
    $json = $result | ConvertTo-Json -Depth 20
    Set-Content -LiteralPath $OutputFile -Value $json -Encoding UTF8 -ErrorAction Stop
    Write-Host "[+] Inventario generado con éxito en: $OutputFile" -ForegroundColor Green
    Write-Host "    Errores registrados: $($errors.Count)" -ForegroundColor Cyan
}
catch {
    Write-Error ("No se pudo exportar el JSON: " + $_.Exception.Message)
    exit 1
}
