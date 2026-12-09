# Usage, Limitations, and Privacy Disclaimer

Hardware Health Analyzer is an experimental tool. Use this report as general guidance regarding the recorded readings, not as confirmation that a component is faulty or has caused an issue.

## What the results mean

- The program can only analyze the data that HWiNFO has included in the CSV. Information may be missing, or a sensor might not correspond to the expected component.
- Frame time spikes are clusters of sensor measurements. They do not by themselves prove that the image froze or that the user noticed a pause.
- Rules and thresholds are experimental and may not be suitable for all hardware, games, or configurations.
- A temporal coincidence between a sensor reading and an anomaly does not prove that one caused the other.
- Recommendations are optional tests. They do not guarantee improvement. Before repairing hardware or changing settings that could affect system safety, consult the manufacturer's instructions or a qualified technician.

Do not make repair, purchasing, or configuration decisions based solely on this report. The program is provided "as is" without any warranty that its results are complete or suitable for a specific situation.

## Data and privacy

Analysis is performed locally. First-time use creates `tools/Hardware_Raw.json` with hardware information collected from the machine; depending on the devices, this may include serial numbers or other identifiers. CSV logs and generated reports may also contain session or hardware details.

This version does not include any feature to send CSV logs, reports, or inventories to the authors. Initial setup may connect to the Internet to download Python and required dependencies.

Before sharing a CSV, a report, or `Hardware_Raw.json`, review it and redact any information you do not wish to make public. Do not publish hardware inventories generated on your computer.

This disclaimer explains the intended operation and its limitations; it does not replace the software license nor does it solely determine its legal scope.
