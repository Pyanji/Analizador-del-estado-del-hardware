#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import sys
from pathlib import Path

# Añadir la carpeta raíz al path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from loaders.csv_loader import load_telemetry


def main():

    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] != "--replace"):
        print("Uso:")
        print("    python tools/create_baseline.py archivo.csv [--replace]")
        return 2

    csv_path = Path(sys.argv[1])

    _, resolver = load_telemetry(
        csv_path,
        return_resolver=True
    )

    baseline_file = Path(__file__).parent / "resolver_reference.json"
    if baseline_file.exists():
        with open(baseline_file, encoding="utf-8") as f:
            reference_data = json.load(f)
        if (
            not isinstance(reference_data, dict)
            or reference_data.get("schema_version") != 1
            or not isinstance(reference_data.get("captures"), dict)
        ):
            raise ValueError(
                "El archivo de referencias no usa el formato por captura (schema_version=1)."
            )
    else:
        reference_data = {"schema_version": 1, "captures": {}}

    captures = reference_data["captures"]
    if csv_path.name in captures and len(sys.argv) != 3:
        raise FileExistsError(
            f"Ya existe una referencia para {csv_path.name}; usa --replace si deseas sustituirla."
        )

    captures[csv_path.name] = resolver.get_selected()

    with open(baseline_file, "w", encoding="utf-8") as f:
        json.dump(
            reference_data,
            f,
            indent=4,
            ensure_ascii=False
        )

    print(f"\n[OK] Referencia creada en:\n{baseline_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
