#!/usr/bin/env python3
# -*- coding: utf-8-sig -*-

"""
config.py
Configuración central y resolución de parámetros del analizador.

La resolución de parámetros se mantiene aquí porque el proyecto no incorpora
un módulo independiente de parámetros. Este componente no diagnostica ni
evalúa hipótesis: únicamente obtiene valores de referencia y conserva su
trazabilidad.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DEBUG = False

# Los parámetros de referencia no son umbrales universales. Los valores
# dependientes del hardware se resuelven a partir de Hardware_Raw.json y de
# fuentes de referencia asociadas al hardware identificado.
THRESHOLDS = {}

CAPTURA = {
    # El recorte se expresa como porcentaje de la duración total de la captura.
    # Con 5 % en ambos extremos se analiza el 90 % central.
    "porcentaje_inicio": 5.0,
    "porcentaje_final": 5.0,
    "activar_recorte": True,
}

# Fuente de referencia para parámetros de fabricante.
# La clave de búsqueda se asocia al hardware identificado; no representa
# un valor universal para todos los procesadores.
FABRICANTE_PARAMETROS = {
    "CPU_TJUNCTION_LIMIT": [
        {
            "manufacturer": "GenuineIntel",
            "match": "12th Gen Intel(R) Core(TM) i5-12400F",
            "value": 100,
            "unit": "°C",
            "source_type": "FABRICANTE",
            "source": "Intel Product Specifications / Tjunction",
            "source_url": (
                "https://www.intel.com/content/www/us/en/products/sku/134587/"
                "intel-core-i512400f-processor-18m-cache-up-to-4-40-ghz/"
                "specifications.html"
            ),
        }
    ]
}

# Alias de sensores: única fuente de verdad para SensorResolver.
COLUMN_ALIASES = {
    "fps": [
        "framerate presented (avg) [fps]",
        "framerate displayed (avg) [fps]",
        "framerate [fps]",
        "cuadros por segundo presented (avg) [fps]",
        "cuadros por segundo displayed (avg) [fps]",
        "cuadros por segundo [fps]",
        "cuadros por segundo",
        "fps",
    ],
    "frametime": [
        "frame time presented (avg) [ms]",
        "frame time presented",
        "frame time [ms]",
        "frame time",
    ],
    "frametime_p99": [
        "frame time presented (99%) [ms]",
        "frame time presented (99%)",
    ],
    "cpu_usage": [
        "uso total de cpu [%]",
        "total cpu usage [%]",
        "cpu total usage [%]",
        "uso total de cpu",
        "total cpu usage",
        "cpu total usage",
        "uso_cpu",
    ],
    "cpu_busy": [
        "cpu busy (avg) [ms]",
        "cpu busy [ms]",
        "cpu busy",
    ],
    "cpu_wait": [
        "cpu wait (avg) [ms]",
        "cpu wait [ms]",
        "cpu wait",
    ],
    "cpu_thread_usage": [
        "uso máximo de cpu / subproceso [%]",
        "max cpu/thread usage [%]",
        "maximum cpu/thread usage [%]",
        "maximum cpu usage per thread [%]",
    ],
    "cpu_prochot": [
        "ia: prochot [yes/no]",
        "ia: prochot [sí/no]",
        "ia: prochot",
    ],
    "gpu_usage": [
        "utilización de gpu [%]",
        "gpu utilization [%]",
        "gpu usage [%]",
        "utilización de gpu",
        "gpu utilization",
        "gpu usage",
        "uso_gpu",
    ],
    "gpu_busy": [
        "gpu busy (avg) [ms]",
        "gpu busy [ms]",
        "gpu busy",
    ],
    "gpu_wait": [
        "gpu wait (avg) [ms]",
        "gpu wait [ms]",
        "gpu wait",
    ],
    "cpu_temp": [
        "cpu entera [°c]",
        "cpu package [°c]",
        "cpu [°c]",
        "temperatura cpu",
        "temp_cpu",
    ],
    "gpu_temp": [
        "temperatura de la gpu [°c]",
        "gpu temperature [°c]",
        "temperatura de la gpu",
        "gpu temperature",
        "temp_gpu",
    ],
    "vrm_temp": [
        "vrm mos [°c]",
        "vrm temperature [°c]",
        "vrm mos",
        "vrm temperature",
        "temp_vrm",
    ],
    "ssd_temp": [
        "temperatura del disco [°c]",
        "drive temperature [°c]",
        "temperatura del disco",
        "drive temperature",
        "temp_ssd",
    ],
    "ssd_temp_2": [
        "temperatura del disco 2 [°c]",
        "drive temperature 2 [°c]",
        "temperatura del disco 2",
        "drive temperature 2",
        "temp_ssd_2",
    ],
    "ssd_temp_3": [
        "temperatura del disco 3 [°c]",
        "drive temperature 3 [°c]",
        "temperatura del disco 3",
        "drive temperature 3",
        "temp_ssd_3",
    ],
    "ssd_read_rate": [
        "tasa de lecturas [mb/s]",
        "read rate [mb/s]",
    ],
    "ram_used": [
        "ram_used",
        "physical memory used [mb]",
        "physical memory used",
        "memoria física utilizada [mb]",
        "memoria física utilizada",
    ],
    "physical_memory_available": [
        "memoria física disponible [mb]",
        "physical memory available [mb]",
    ],
    "virtual_memory_committed": [
        "memoria virtual comprometida [mb]",
        "virtual memory committed [mb]",
        "committed virtual memory [mb]",
    ],
    "virtual_memory_available": [
        "memoria virtual disponible [mb]",
        "virtual memory available [mb]",
    ],
    "pagefile_usage": [
        "uso del archivo de página [%]",
        "page file usage [%]",
        "pagefile usage [%]",
    ],
    "vram_used": [
        "vram_used",
        "gpu d3d memory dedicated [mb]",
        "gpu memory usage [mb]",
        "memoria dedicada d3d gpu [mb]",
        "memoria dedicada d3d gpu",
        "dedicated d3d gpu memory",
        "vram_mb",
    ],
    "cpu_clock": [
        "cpu_clock",
        "relojes núcleo (avg) [mhz]",
        "core clocks (avg) [mhz]",
        "relojes núcleo",
        "frecuencia cpu",
    ],
    "cpu_effective_clock": [
        "average effective clock [mhz]",
        "core effective clocks (avg) [mhz]",
        "reloj efectivo promedio [mhz]",
        "reloj efectivo promedio",
        "effective clock average [mhz]",
        "effective clock",
    ],
    "gpu_clock": [
        "gpu_clock",
        "reloj gpu [mhz]",
        "gpu clock [mhz]",
        "frecuencia gpu",
    ],
    "gpu_effective_clock": [
        "reloj gpu (efectivo) [mhz]",
        "gpu clock (effective) [mhz]",
        "gpu effective clock [mhz]",
        "reloj gpu efectivo",
        "gpu effective clock",
    ],
    "gpu_hotspot_temp": [
        "gpu hot spot temperature [°c]",
        "gpu hot spot temperature",
        "temperatura de punto caliente de gpu [°c]",
        "gpu hotspot temperature [°c]",
        "gpu junction temperature [°c]",
        "temperatura de punto caliente de gpu",
        "gpu hotspot temperature",
        "gpu junction temperature",
        "hotspot gpu",
    ],
    "gpu_thermal_limit_usage": [
        "límites térmicos de la gpu (avg) [%]",
        "gpu thermal limits (avg) [%]",
        "gpu thermal limit (avg) [%]",
        "gpu thermal limit usage [%]",
        "gpu thermal limit",
    ],
    "gpu_hotspot_thermal_limit_usage": [
        "límite térmico del hotspot de la gpu [%]",
        "gpu hot spot thermal limit [%]",
        "gpu hotspot thermal limit usage [%]",
        "gpu hotspot thermal limit [%]",
    ],
    "gpu_memory_thermal_limit_usage": [
        "límite térmico de memoria de gpu [%]",
        "gpu memory thermal limit [%]",
        "gpu memory thermal limit usage [%]",
    ],
}

ESTADOS_PARAMETRO = {"RESUELTO", "NO_RESUELTO", "NO_APLICABLE"}


def _parametro(
    identificador: str,
    descripcion: str,
    tipo: str,
    unidad: str,
    dependencia: str,
    origen: str,
    aplicabilidad: str,
    value: Any = None,
    status: str = "NO_RESUELTO",
    **extra: Any,
) -> dict[str, Any]:
    if status not in ESTADOS_PARAMETRO:
        raise ValueError(f"Estado de parámetro no válido: {status}")

    resultado = {
        "identificador": identificador,
        "descripcion": descripcion,
        "tipo": tipo,
        "unidad": unidad,
        "dependencia": dependencia,
        "origen": origen,
        "aplicabilidad": aplicabilidad,
        "value": value,
        "status": status,
    }
    resultado.update(extra)
    return resultado


def _no_resuelto(
    identificador: str,
    descripcion: str,
    tipo: str,
    unidad: str,
    dependencia: str,
    origen: str,
    aplicabilidad: str,
    motivo: str,
) -> dict[str, Any]:
    return _parametro(
        identificador,
        descripcion,
        tipo,
        unidad,
        dependencia,
        origen,
        aplicabilidad,
        value=None,
        status="NO_RESUELTO",
        motivo_no_resuelto=motivo,
    )


def _leer_hardware_raw(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}

    try:
        with path.open("r", encoding="utf-8-sig") as fh:
            raw = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}

    return raw if isinstance(raw, dict) else {}


def _resolver_catalogo_fabricante(
    identificador: str,
    hardware_item: dict[str, Any] | None,
) -> dict[str, Any]:
    referencias = FABRICANTE_PARAMETROS.get(identificador, [])
    nombre = str((hardware_item or {}).get("Name", "")).strip()
    fabricante = str((hardware_item or {}).get("Manufacturer", "")).strip()

    for referencia in referencias:
        patron = str(referencia.get("match", "")).strip()
        fabricante_ref = str(referencia.get("manufacturer", "")).strip()

        if (
            nombre
            and patron
            and patron.lower() in nombre.lower()
            and (
                not fabricante_ref
                or fabricante_ref.lower() == fabricante.lower()
            )
        ):
            return _parametro(
                identificador,
                "Temperatura máxima de unión especificada para el procesador identificado.",
                "NUMERIC",
                referencia.get("unit", "°C"),
                "HARDWARE",
                "ESPECIFICACION_CPU",
                "CPU",
                value=referencia.get("value"),
                status="RESUELTO",
                source_type=referencia.get("source_type"),
                source=referencia.get("source"),
                source_url=referencia.get("source_url"),
                hardware_match=patron,
            )

    return _no_resuelto(
        identificador,
        "Temperatura máxima de unión especificada para el procesador identificado.",
        "NUMERIC",
        "°C",
        "HARDWARE",
        "ESPECIFICACION_CPU",
        "CPU",
        "No existe una referencia de fabricante resuelta para el CPU identificado.",
    )


def _resolver_limite_termico_hwinfo(
    data: dict[str, Any] | None,
    temperatura_key: str,
    porcentaje_key: str,
    identificador: str,
    descripcion: str,
) -> dict[str, Any]:
    """Resuelve un límite térmico a partir de pares de sensores HWiNFO."""
    if not isinstance(data, dict):
        return _no_resuelto(identificador, descripcion, "NUMERIC", "°C", "HARDWARE", "TELEMETRIA_HARDWARE", "GPU", "No hay telemetría disponible para resolver el límite térmico.")
    temperaturas = data.get(temperatura_key)
    porcentajes = data.get(porcentaje_key)
    if not isinstance(temperaturas, list) or not isinstance(porcentajes, list):
        return _no_resuelto(identificador, descripcion, "NUMERIC", "°C", "HARDWARE", "TELEMETRIA_HARDWARE", "GPU", "No están disponibles los sensores necesarios de HWiNFO.")
    estimaciones = []
    for temperatura, porcentaje in zip(temperaturas, porcentajes):
        try:
            t = float(temperatura)
            p = float(porcentaje)
        except (TypeError, ValueError):
            continue
        if t < 0 or p <= 0:
            continue
        estimaciones.append(t * 100.0 / p)
    if not estimaciones:
        return _no_resuelto(identificador, descripcion, "NUMERIC", "°C", "HARDWARE", "TELEMETRIA_HARDWARE", "GPU", "No existen muestras emparejadas válidas para resolver el límite térmico.")
    estimaciones.sort()
    n = len(estimaciones)
    mitad = n // 2
    mediana = estimaciones[mitad] if n % 2 else (estimaciones[mitad - 1] + estimaciones[mitad]) / 2.0
    media = sum(estimaciones) / n
    varianza = sum((x - media) ** 2 for x in estimaciones) / n
    desviacion = varianza ** 0.5
    return _parametro(
        identificador, descripcion, "NUMERIC", "°C", "HARDWARE",
        "TELEMETRIA_HARDWARE", "GPU", value=round(mediana, 1),
        status="RESUELTO", source_type="HWiNFO",
        source=f"Telemetría HWiNFO: {temperatura_key} + {porcentaje_key}; límite resuelto a partir de las muestras emparejadas",
        derivation_method="mediana de T / (P / 100)", sample_count=n,
        estimate_mean=round(media, 3), estimate_std=round(desviacion, 3),
        source_sensors=[temperatura_key, porcentaje_key],
    )


def resolver_parametros_hardware(hardware_path: Path, telemetry: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Resuelve los parámetros de SPEC-0009 que actualmente puede obtener
    el proyecto sin introducir valores sustitutivos.

    Esta función no aplica reglas de diagnóstico.
    """
    raw = _leer_hardware_raw(hardware_path)

    if not raw:
        return {
            "estado": "NO_DISPONIBLE",
            "ruta": str(hardware_path),
            "parametros": {},
            "identificacion": {},
            "errores_recoleccion": [],
        }

    data = raw.get("data", {})
    memory = data.get("memory", [])
    if not isinstance(memory, list):
        memory = []

    cpu_list = data.get("cpu", [])
    cpu = (
        cpu_list[0]
        if isinstance(cpu_list, list)
        and len(cpu_list) == 1
        and isinstance(cpu_list[0], dict)
        else None
    )

    gpu_list = data.get("gpu", [])
    gpu = (
        gpu_list[0]
        if isinstance(gpu_list, list)
        and len(gpu_list) == 1
        and isinstance(gpu_list[0], dict)
        else None
    )

    ram_bytes = sum(
        item.get("CapacityBytes", 0)
        for item in memory
        if isinstance(item, dict)
        and isinstance(item.get("CapacityBytes"), (int, float))
    )

    if ram_bytes > 0:
        ram_capacity = _parametro(
            "RAM_CAPACITY",
            "Capacidad total de memoria RAM instalada.",
            "NUMERIC",
            "MB",
            "HARDWARE",
            "MECANISMO_RESOLUCION_PARAMETRO",
            "RAM",
            value=int(ram_bytes / (1024 ** 2)),
            status="RESUELTO",
            source="Hardware_Raw.json:data.memory[*].CapacityBytes",
        )
    else:
        ram_capacity = _no_resuelto(
            "RAM_CAPACITY",
            "Capacidad total de memoria RAM instalada.",
            "NUMERIC",
            "MB",
            "HARDWARE",
            "MECANISMO_RESOLUCION_PARAMETRO",
            "RAM",
            "No se pudo determinar la capacidad a partir de Hardware_Raw.json.",
        )

    vram_bytes = gpu.get("DedicatedVideoMemoryBytes") if gpu else None
    vram_source = gpu.get("DedicatedVideoMemorySource") if gpu else None

    if isinstance(vram_bytes, (int, float)) and vram_bytes > 0:
        vram_capacity = _parametro(
            "VRAM_CAPACITY",
            "Capacidad de memoria gráfica dedicada disponible para la GPU identificada.",
            "NUMERIC",
            "MB",
            "HARDWARE",
            "MECANISMO_RESOLUCION_PARAMETRO",
            "VRAM",
            value=int(vram_bytes / (1024 ** 2)),
            status="RESUELTO",
            source=(
                "Hardware_Raw.json:data.gpu[0].DedicatedVideoMemoryBytes "
                f"({vram_source or 'origen no indicado'})"
            ),
        )
    else:
        vram_capacity = _no_resuelto(
            "VRAM_CAPACITY",
            "Capacidad de memoria gráfica dedicada disponible para la GPU identificada.",
            "NUMERIC",
            "MB",
            "HARDWARE",
            "MECANISMO_RESOLUCION_PARAMETRO",
            "VRAM",
            "No se pudo determinar la VRAM dedicada a partir de Hardware_Raw.json.",
        )

    cpu_tjunction = _resolver_catalogo_fabricante(
        "CPU_TJUNCTION_LIMIT",
        cpu,
    )

    gpu_edge = _resolver_limite_termico_hwinfo(
        telemetry,
        "gpu_temp",
        "gpu_thermal_limit_usage",
        "GPU_EDGE_LIMIT",
        "Límite térmico de referencia para la temperatura Edge de la GPU identificada.",
    )

    gpu_hotspot = _resolver_limite_termico_hwinfo(
        telemetry,
        "gpu_hotspot_temp",
        "gpu_hotspot_thermal_limit_usage",
        "GPU_HOTSPOT_LIMIT",
        "Límite térmico de referencia para la temperatura Hotspot/Junction de la GPU identificada.",
    )

    refresh_rate = gpu.get("CurrentRefreshRate") if gpu else None
    if isinstance(refresh_rate, (int, float)) and refresh_rate > 0:
        refresh = _parametro(
            "REFRESH_RATE",
            "Frecuencia de actualización de la pantalla utilizada durante la sesión.",
            "NUMERIC",
            "Hz",
            "CONTEXTO",
            "IDENTIFICACION_MONITOR",
            "FPS",
            value=int(refresh_rate),
            status="RESUELTO",
            source="Hardware_Raw.json:data.gpu[0].CurrentRefreshRate",
        )
    else:
        refresh = _no_resuelto(
            "REFRESH_RATE",
            "Frecuencia de actualización de la pantalla utilizada durante la sesión.",
            "NUMERIC",
            "Hz",
            "CONTEXTO",
            "IDENTIFICACION_MONITOR",
            "FPS",
            "No se pudo determinar la frecuencia de actualización desde Hardware_Raw.json.",
        )

    parametros = {
        "RAM_CAPACITY": ram_capacity,
        "VRAM_CAPACITY": vram_capacity,
        "CPU_TJUNCTION_LIMIT": cpu_tjunction,
        "GPU_EDGE_LIMIT": gpu_edge,
        "GPU_HOTSPOT_LIMIT": gpu_hotspot,
        "REFRESH_RATE": refresh,
    }


    identificacion = {
        "cpu": {
            "name": cpu.get("Name") if cpu else None,
            "manufacturer": cpu.get("Manufacturer") if cpu else None,
            "cores": cpu.get("NumberOfCores") if cpu else None,
            "logical_processors": cpu.get("NumberOfLogicalProcessors") if cpu else None,
        },
        "gpu": {
            "name": gpu.get("Name") if gpu else None,
            "manufacturer": gpu.get("Manufacturer") if gpu else None,
            "device_id": gpu.get("DeviceID") if gpu else None,
            "pnp_device_id": gpu.get("PNPDeviceID") if gpu else None,
            "vram_source": vram_source,
        },
        "memory_modules": len(memory),
    }

    return {
        "estado": "OK" if not raw.get("errors") else "CON_ERRORES_DE_RECOLECCION",
        "schema_version": raw.get("schema_version"),
        "collected_at": raw.get("collected_at"),
        "identificacion": identificacion,
        "parametros": parametros,
        "errores_recoleccion": raw.get("errors", []),
        "fuente_hardware": str(hardware_path),
    }


def cargar_y_resolver_hardware(hardware_path: Path, telemetry: dict[str, Any] | None = None) -> dict[str, Any]:
    """Alias estable para el punto de entrada de resolución de hardware."""
    return resolver_parametros_hardware(hardware_path, telemetry)
