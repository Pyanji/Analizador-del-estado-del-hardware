# Hardware Health Analyzer

A free, experimental tool for reading CSV files exported by HWiNFO and summarizing hardware measurements during a gaming session.

[Leer en español](README.md)

## What it does

- Summarizes processor, graphics card, temperature, and memory data when those readings are present in the capture.
- Records spikes in frame-time measurements. A measured spike does not necessarily mean the player noticed a pause.
- Generates reports alongside the analyzed CSV.
<img width="615" height="1361" alt="Data_Provenance_FO76" src="https://github.com/user-attachments/assets/cc78f5b8-ef04-40fb-b8a7-7c3f7cecc201" />

The report describes available data; it does not identify the cause of an issue on its own. Read the [usage and privacy disclaimer](DISCLAIMER_EN.md) before sharing captures or reports.

## Language support

The analyzer recognizes HWiNFO sensor names in both English and Spanish. Reports are generated in Spanish by default. Choose English with `--lang en` or use `Drag_Here_EN.bat` in the portable package. For Spanish, use `--lang es` or `Arrastrar_Aqui.bat`.

## Download for Windows

The [Releases](../../releases) page provides two options:

- **Installer:** download `Instalador_Hardware_Health_Analyzer.exe` and run it. It installs the program for your Windows user and creates `Analizar_CSV_Hardware.bat` on the Desktop. Drag one or more HWiNFO CSV files onto that shortcut.
- **Portable:** download `Hardware_Health_Analyzer_Portable.zip`, extract it, and drag the CSV onto `Arrastrar_Aqui.bat` for Spanish reports or `Drag_Here_EN.bat` for English reports.

Initial setup requires an Internet connection to obtain Python and its dependencies. If Python 3.14 is unavailable, setup attempts to install it through winget.

## Source code

The source code is in [`Codigo_Fuente/`](Codigo_Fuente/). The installer and portable package are distributed separately under Releases.

## Scope and limitations

The program is under development and its rules are experimental. It describes available sensor readings; it is not a professional diagnostic tool and does not by itself prove the cause of an issue, a bottleneck, or that a recorded irregularity was perceived during gameplay. Recommendations are exploratory tests, not guarantees of improvement. Read the [usage and privacy disclaimer](DISCLAIMER_EN.md).

## Data and privacy

Analysis runs locally and reports are written to your computer. The application creates `Hardware_Raw.json` with hardware inventory data; depending on your devices, it may contain serial numbers or other identifiers. Review that file, CSV logs, and reports and redact anything you do not want to disclose before sharing them.

Installation may connect to the Internet to download Python and dependencies. This version does not implement sending CSV logs or hardware inventories to the authors.

## License

This project is distributed under the [MIT License](LICENSE). See [DISCLAIMER_EN.md](DISCLAIMER_EN.md) for the limits of the analysis. Third-party dependencies retain their own licenses. Documentation and generated reports are available in Spanish and English.
