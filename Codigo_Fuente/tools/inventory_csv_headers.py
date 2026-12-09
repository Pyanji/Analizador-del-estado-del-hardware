"""
inventory_csv_headers.py

Genera un inventario de todos los encabezados de un CSV limpio de HWiNFO.

Salida:
    Inventario_Columnas.txt

Se guarda en la misma carpeta que el CSV seleccionado.
"""

import sys
from pathlib import Path

# Añadir la carpeta raíz del proyecto al PYTHONPATH
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from collections import Counter
from tkinter import Tk, filedialog

import pandas as pd

from loaders.csv_loader import sanitize


def seleccionar_csv():
    """Abre un diálogo para seleccionar el CSV."""

    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    archivo = filedialog.askopenfilename(
        title="Selecciona el CSV limpio",
        filetypes=[("Archivos CSV", "*.csv")]
    )

    root.destroy()

    if not archivo:
        return None

    return Path(archivo)


def generar_inventario(csv_path):

    # Sólo cargamos los encabezados
    df = pd.read_csv(
        csv_path,
        sep=";",
        nrows=0,
        encoding="utf-8-sig"
    )

    columnas = list(df.columns)

    normalizadas = [sanitize(col) for col in columnas]

    contador = Counter(normalizadas)

    salida = csv_path.parent / "Inventario_Columnas.txt"

    with open(salida, "w", encoding="utf-8") as f:

        f.write("=" * 90 + "\n")
        f.write("INVENTARIO DE ENCABEZADOS DEL CSV\n")
        f.write("=" * 90 + "\n\n")

        f.write(f"Archivo          : {csv_path.name}\n")
        f.write(f"Total columnas   : {len(columnas)}\n")
        f.write(f"Únicas           : {len(contador)}\n")
        f.write(f"Repetidas        : {sum(v > 1 for v in contador.values())}\n\n")

        for i, (original, normalizada) in enumerate(zip(columnas, normalizadas), start=1):

            f.write("-" * 90 + "\n")
            f.write(f"[{i:03d}]\n\n")

            f.write(f"Original      : {original}\n")
            f.write(f"Normalizado   : {normalizada}\n")

            if contador[normalizada] > 1:
                f.write(f"Repeticiones  : {contador[normalizada]}\n")

            f.write("\n")

        f.write("=" * 90 + "\n")
        f.write("ENCABEZADOS NORMALIZADOS REPETIDOS\n")
        f.write("=" * 90 + "\n\n")

        hay_repetidos = False

        for nombre in sorted(contador):

            if contador[nombre] > 1:

                hay_repetidos = True

                f.write(f"{nombre}\n")
                f.write(f"    Apariciones : {contador[nombre]}\n\n")

        if not hay_repetidos:
            f.write("No se encontraron encabezados repetidos.\n")

    print("\nInventario generado correctamente.\n")
    print(salida)


def main():

    csv = seleccionar_csv()

    if csv is None:
        print("No se seleccionó ningún archivo.")
        return

    generar_inventario(csv)


if __name__ == "__main__":
    main()