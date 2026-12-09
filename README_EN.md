# Hardware Health Analyzer

Free, experimental tool for reading CSV files exported by HWiNFO and creating a summary of hardware measurements during a gaming session.

[Leer en español](README.md)

## What it does

- Summarizes processor, graphics card, temperature, and memory information when that data appears in the capture.
- Logs spikes in frame time measurements. A measured spike does not necessarily mean the user noticed a stutter or pause.
- Generates reports alongside the analyzed CSV.

The report describes available data; it does not by itself identify the cause of an issue. Read the [usage and privacy disclaimer](DISCLAIMER_EN.md) before sharing captures or reports.

> **HWiNFO64 Language Support:**  
> Starting with version `v1.1.0`, the analyzer automatically recognizes sensor names exported by **HWiNFO64 in both English and Spanish**, without needing to change the software's language settings.

<img width="1350" height="1091" alt="Informe_Diagnostico" src="https://github.com" />

## Download for Windows

In **Releases**, you will find two options:

- **Installer:** download `Instalador_Hardware_Health_Analyzer.exe` and run it. It installs the program on your Windows user account and creates `Analizar_CSV_Hardware.bat` on the Desktop. Drag and drop one or more HWiNFO CSV files onto that shortcut.
- **Portable:** download `Hardware_Health_Analyzer_Portable.zip`, extract it, and drag and drop the CSV onto `Arrastrar_Aqui.bat`.

Initial setup requires an Internet connection to obtain Python (3.11 or higher) and its dependencies. If no compatible Python version is detected, the setup attempts to install Python 3.14 via `winget`.

## Source code

The source code is located in `Codigo_Fuente/`. The installer and portable package are distributed separately under **Releases**.

## Scope and limitations

This program is under active development and its rules are experimental. It describes the available sensor readings; it is not a professional diagnostic tool and does not by itself prove the cause of a problem, a bottleneck, or that a recorded irregularity was perceived during gameplay. Recommendations are exploratory tests, not guarantees of improvement. Read [DISCLAIMER_EN.md](DISCLAIMER_EN.md).

## Data and privacy

Analysis runs locally and reports are written to your computer. The application creates a `Hardware_Raw.json` file containing hardware inventory collected from your PC; depending on your devices, it may include serial numbers or other identifiers. Do not publish or share that JSON file, CSV logs, or reports without reviewing them and redacting any data you do not wish to disclose.

Installation may connect to the Internet to download Python and dependencies. The code in this version does not implement sending CSV logs or hardware inventories to the authors.

## License

This project is distributed under the [MIT](LICENSE) license. Also consult [DISCLAIMER_EN.md](DISCLAIMER_EN.md) to understand the limits of the analysis. Third-party dependencies retain their own licenses.
