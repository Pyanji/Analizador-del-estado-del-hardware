#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import io
import json
import sys

from contextlib import redirect_stdout
from pathlib import Path

# Añadir la carpeta raíz al path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from loaders.csv_loader import load_telemetry


def main():

    if len(sys.argv) < 2:
        print("Uso:")
        print("    python tools/test_regression.py archivo1.csv [archivo2.csv ...]")
        return 2

    reference_file = ROOT / "tools" / "resolver_reference.json"

    with open(reference_file, encoding="utf-8") as f:
        reference_data = json.load(f)

    captures = reference_data.get("captures")
    if not isinstance(captures, dict):
        raise ValueError(
            "La referencia debe contener un objeto 'captures' con una entrada por CSV."
        )

    failures = 0

    for csv_file in sys.argv[1:]:

        csv_path = Path(csv_file)

        print("=" * 60)
        print(csv_path.name)
        print("=" * 60)

        try:
            reference = captures.get(csv_path.name)
            if not isinstance(reference, dict):
                print("\nFAIL\n")
                print(
                    "No hay una referencia específica para este CSV en "
                    "tools/resolver_reference.json."
                )
                failures += 1
                continue

            buffer = io.StringIO()

            with redirect_stdout(buffer):

                _, resolver = load_telemetry(
                    csv_path,
                    return_resolver=True
                )

            selected = resolver.get_selected()

            errors = []

            # -------------------------------------------------
            # Sensores faltantes
            # -------------------------------------------------

            missing = sorted(set(reference) - set(selected))

            if missing:
                errors.append(
                    "Sensores faltantes:\n    "
                    + "\n    ".join(missing)
                )

            # -------------------------------------------------
            # Sensores inesperados
            # -------------------------------------------------

            extra = sorted(set(selected) - set(reference))

            if extra:
                errors.append(
                    "Sensores inesperados:\n    "
                    + "\n    ".join(extra)
                )

            # -------------------------------------------------
            # Comparación
            # -------------------------------------------------

            for metric in sorted(set(reference) & set(selected)):

                expected = reference[metric]
                current = selected[metric]

                differences = []

                for field in ("column", "position", "match"):

                    if expected[field] != current[field]:
                        differences.append(
                            f"    {field}: "
                            f"esperado={expected[field]!r} "
                            f"obtenido={current[field]!r}"
                        )

                if differences:

                    errors.append(metric)
                    errors.extend(differences)

            # -------------------------------------------------
            # Resultado
            # -------------------------------------------------

            if errors:
                failures += 1

                print("\nFAIL\n")

                for error in errors:
                    print(error)

            else:

                print("\nPASS")

        except Exception as e:
            failures += 1
            print(f"\n[ERROR] {e}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
