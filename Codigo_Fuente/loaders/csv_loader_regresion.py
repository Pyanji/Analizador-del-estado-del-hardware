import csv
import re
from pathlib import Path

import pandas as pd

from config import DEBUG
from loaders.sensor_resolver import (
    build_column_index,
    SensorResolver,
)


def is_sensor_header(row: list[str]) -> bool:
    """
    Detecta si una fila corresponde a una nueva cabecera de sensores
    generada por HWiNFO durante la captura.
    """
    if not row or len(row) < 3:
        return False

    def limpiar(texto: str) -> str:
        return " ".join(str(texto).replace("\ufeff", "").split()).strip()

    unidades = {
        "°C", "MHz", "GB", "%", "W", "V",
        "RPM", "B/s", "KB/s", "MB/s", "A",
        "FPS", "ms"
    }

    if sum(1 for c in row[:15] if limpiar(c) in unidades) > 2:
        return False

    primera = limpiar(row[0]).lower()

    return any(x in primera for x in (
        "date",
        "time",
        "fecha",
        "hora",
        "datum",
        "zeit",
    ))


def detect_properties(file: Path) -> tuple[str, str]:
    encodings = ("utf-8-sig", "utf-8", "cp1252", "latin1")

    encoding = "utf-8"

    for enc in encodings:
        try:
            with open(file, encoding=enc) as f:
                f.readline()
            encoding = enc
            break
        except Exception:
            pass

    with open(file, encoding=encoding, errors="ignore") as f:
        sample = f.read(32768)

    try:
        dialect = csv.Sniffer().sniff(
            sample,
            delimiters=[",", ";", "\t", "|"]
        )
        delimiter = dialect.delimiter
    except Exception:
        delimiter = ";" if ";" in sample else ","

    return encoding, delimiter


def sanitize(text: str) -> str:

    if text is None:
        return ""

    text = str(text)

    text = (
        text.replace("\ufeff", "")
            .replace("\x00", "")
            .replace("\t", " ")
    )

    return re.sub(r"\s+", " ", text).strip()


def read_csv(file_path: Path) -> pd.DataFrame:
    """
    Lee un CSV de HWiNFO.

    Reglas:
    - La primera cabecera válida define definitivamente el esquema.
    - Las cabeceras posteriores de HWiNFO se consideran footer y se ignoran.
    - Ninguna cabecera posterior puede modificar la correspondencia
      posición -> columna de los datos ya leídos.
    - Las filas más cortas se rellenan con cadenas vacías.
    - Las filas más largas se recortan únicamente si contienen el campo
      vacío final que HWiNFO puede añadir.
    """

    encoding, delimiter = detect_properties(file_path)

    headers = None
    expected_columns = 0
    data_rows = []

    with open(file_path, encoding=encoding, errors="replace") as f:
        reader = csv.reader(f, delimiter=delimiter)

        for numero_fila, row in enumerate(reader, start=1):

            row = [sanitize(x) for x in row]

            if not row:
                continue

            # ---------------------------------------------------------
            # CABECERA / FOOTER
            # ---------------------------------------------------------
            if is_sensor_header(row):

                # Primera cabecera: define el esquema definitivo.
                if headers is None:
                    headers = row
                    expected_columns = len(headers)

                    if DEBUG:
                        print(
                            f"[DEBUG] Cabecera inicial en línea "
                            f"{numero_fila}: {expected_columns} columnas"
                        )

                # Cualquier cabecera posterior es el footer de HWiNFO.
                else:
                    if DEBUG:
                        print(
                            f"[DEBUG] Footer final ignorado en línea "
                            f"{numero_fila}: {len(row)} columnas"
                        )

                    break

                continue

            # ---------------------------------------------------------
            # TODAVÍA NO HAY CABECERA
            # ---------------------------------------------------------
            if headers is None:
                continue

            # ---------------------------------------------------------
            # FILAS DE DATOS
            # ---------------------------------------------------------
            if len(row) < expected_columns:
                row.extend([""] * (expected_columns - len(row)))

            elif len(row) > expected_columns:

                # HWiNFO puede añadir un campo vacío final.
                if len(row) == expected_columns + 1 and row[-1] == "":
                    row = row[:-1]

                else:
                    if DEBUG:
                        print(
                            f"[WARN] Línea {numero_fila}: "
                            f"{len(row)} columnas; se esperaban "
                            f"{expected_columns}. Se recorta."
                        )

                    row = row[:expected_columns]

            data_rows.append(row)

    if headers is None:
        raise ValueError(
            "No se encontró ninguna cabecera válida en el CSV."
        )

    # ---------------------------------------------------------
    # DATAFRAME
    # ---------------------------------------------------------
    df = pd.DataFrame(
        data_rows,
        columns=headers
    )

    if DEBUG:
        print(
            f"[DEBUG] Resultado CSV: "
            f"{len(df)} filas x {len(df.columns)} columnas"
        )

    return df


from typing import Union

def load_telemetry(
    file_path: Path,
    return_resolver: bool = False
) -> tuple[dict, SensorResolver] | dict:

    df = read_csv(file_path)

    print(f"[*] CSV cargado: {len(df)} muestras, {len(df.columns)} columnas")

    from config import CAPTURA

    if "Time" in df.columns:
        df = df.dropna(subset=["Time"]).copy()
        tiempos = pd.to_timedelta(df["Time"], errors="coerce")
        df = df.loc[tiempos.notna()].copy()
        tiempos = tiempos.loc[tiempos.notna()]

        inicio = tiempos.iloc[0]
        fin = tiempos.iloc[-1]

        inicio_analisis = inicio + pd.Timedelta(
            minutes=CAPTURA["descartar_inicio_min"]
        )
        fin_analisis = fin - pd.Timedelta(
            minutes=CAPTURA["descartar_final_min"]
        )

        df = df.loc[
            (tiempos >= inicio_analisis) &
            (tiempos <= fin_analisis)
        ].copy()

    print(f"[*] Muestras analizadas: {len(df)}")

    mapeo_maestro = {
        'fps': [
            'cuadros por segundo presented (avg) [fps]',
            'cuadros por segundo displayed (avg) [fps]',
            'cuadros por segundo [fps]',
            'cuadros por segundo',
            'fps'
        ],
        "frametime": [
            "pedazo de tiempo [ms]",
            "frame time presented (avg) [ms]",
            "frame time",
            "pedazo de tiempo",
        ],
        "cpu_busy": [
            "uso total de cpu",
            "total cpu usage",
            "cpu total usage",
            "uso_cpu",
        ],
        "gpu_busy": [
            "utilización de gpu",
            "gpu utilization",
            "gpu usage",
            "uso_gpu",
        ],
        "cpu_temp": ["máximo de núcleo", "cpu entera", "cpu [°c]", "temp_cpu"],
        "gpu_temp": ["temperatura de la gpu", "gpu temperature", "temp_gpu"],
        "vrm_temp": ["vrm mos", "vrm temperature", "temp_vrm"],
        "ssd_temp": ["temperatura del disco", "drive temperature", "temp_ssd"],
        "ram_used": ["ram_used", "memoria física utilizada"],
        "vram_used": [
            "vram_used",
            "memoria dedicada d3d gpu",
            "dedicated d3d gpu memory",
            "vram_mb",
        ],
        "cpu_clock": [
            "cpu_clock",
            "core clocks",
            "frecuencia cpu",
            "relojes núcleo",
            "reloj efectivo promedio",
        ],
        "gpu_clock": [
            "gpu_clock",
            "gpu clock",
            "frecuencia gpu",
            "reloj gpu",
        ],
    }

    data = {}

    column_index = build_column_index(df.columns)

    resolver = SensorResolver(df.columns.tolist(), column_index)

    for clave, lista_alias in mapeo_maestro.items():

        serie = resolver.get_series(df, clave, lista_alias)

        if serie is None:
            print(
                f"[!] Aviso: No se encontró columna para '{clave}'. "
                "El sensor queda sin datos."
            )
            data[clave] = [float("nan")] * len(df)
            continue

        if isinstance(serie, pd.DataFrame):
            if DEBUG:
                print(f"[!] {clave}: {len(serie.columns)} columnas duplicadas")
                print(serie.columns.tolist())

            serie = serie.iloc[:, 0]

        raw = (
            serie
            .astype(str)
            .str.replace(",", ".", regex=False)
            .str.strip()
        )

        serie = pd.to_numeric(raw, errors="coerce")

        if DEBUG and clave == "cpu_busy":
            print(f"\nColumna seleccionada para cpu_busy: {serie.name}")
            print(serie.describe())

            print("\nValores CPU Busy superiores a 100 ms:\n")

            tiempo = data.get("time", [])

            for i, v in serie.items():
                if pd.notna(v) and v > 100:
                    if i < len(tiempo):
                        print(
                            f"Fila {i:6d} | Tiempo: {tiempo[i]:10.3f} s | CPU Busy: {v:.2f} ms"
                        )
                    else:
                        print(f"Fila {i:6d} | CPU Busy: {v:.2f} ms")

        if clave == "frametime":
            serie = serie.mask(serie > 5000)

        data[clave] = serie.tolist()

    if return_resolver:
        return data, resolver

    return data