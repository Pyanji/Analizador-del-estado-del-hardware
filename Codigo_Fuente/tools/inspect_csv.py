#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from loaders.csv_loader import load_telemetry

def main():
    if len(sys.argv) < 2:
        print("[!] Error: Arrastra un archivo CSV para inspeccionar su estructura.")
        return

    csv_path = Path(sys.argv[1])
    
    # SOLUCIÓN CAUTELA 1: Añadir timestamp (AñoMesDía_HoraMinutoSegundo) al JSON
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_json = ROOT / "tools" / f"estructura_{csv_path.stem}_{timestamp}.json"

    print(f"[*] Inspeccionando mapeo de sensores para: {csv_path.name}")

    try:
        # Interfaces validadas según tu arquitectura actual
        _, resolver = load_telemetry(csv_path, return_resolver=True)
        selected_sensors = resolver.get_selected()

        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(selected_sensors, f, indent=4, ensure_ascii=False)

        print(f"[+] Inspección finalizada con éxito.")
        print(f"[+] Estructura extraída guardada en: tools/{output_json.name}")
        print("\n[⚠️ CAUTELA 2 - RECORDATORIO IMPORTANTE]")
        print("    El archivo JSON refleja únicamente la decisión automática del resolver.")
        print("    DEBES realizar una revisión manual del archivo generado para confirmar")
        print("    que las columnas y posiciones asignadas se corresponden con tu hardware real.")

    except Exception as e:
        print(f"[!] Error durante la inspección: {e}")

    try:
        input("\nPresiona Intro para cerrar...")
    except (EOFError, KeyboardInterrupt):
        pass

if __name__ == "__main__":
    main()
