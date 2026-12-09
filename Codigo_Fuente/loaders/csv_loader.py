import csv
import math
import re
from pathlib import Path

import pandas as pd

from config import DEBUG, CAPTURA, COLUMN_ALIASES
from loaders.sensor_resolver import build_column_index, SensorResolver


def is_sensor_header(row: list[str]) -> bool:
    """Detecta una cabecera de sensores generada por HWiNFO."""
    if not row or len(row) < 3:
        return False

    def limpiar(texto: str) -> str:
        return " ".join(str(texto).replace("\ufeff", "").split()).strip()

    unidades = {
        "°C", "MHz", "GB", "%", "W", "V",
        "RPM", "B/s", "KB/s", "MB/s", "A",
        "FPS", "ms",
    }

    if sum(1 for c in row[:15] if limpiar(c) in unidades) > 2:
        return False

    primera = limpiar(row[0]).lower()

    return any(x in primera for x in (
        "date", "time", "fecha", "hora", "datum", "zeit"
    ))


def detect_properties(file: Path) -> tuple[str, str]:
    """Detecta de forma robusta la codificación y el delimitador del CSV."""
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
            delimiters=[",", ";", "\t", "|"],
        )
        delimiter = dialect.delimiter
    except Exception:
        delimiter = ";" if ";" in sample else ","

    return encoding, delimiter


def sanitize(text: str) -> str:
    """Limpia caracteres problemáticos sin alterar el contenido semántico."""
    if text is None:
        return ""

    text = str(text).replace("\ufeff", "").replace("\x00", "").replace("\t", " ")
    return re.sub(r"\s+", " ", text).strip()


def read_csv(file_path: Path) -> pd.DataFrame:
    """
    Lee un CSV de HWiNFO conservando el esquema de la primera cabecera válida.

    - La primera cabecera define definitivamente la correspondencia posición -> columna.
    - Cualquier cabecera posterior se trata como footer y se ignora.
    - Las filas cortas se rellenan.
    - Una fila con exactamente una columna adicional vacía se ajusta eliminando
      únicamente ese campo final.
    - Otras filas largas se recortan al esquema establecido.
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

            if is_sensor_header(row):
                if headers is None:
                    headers = row
                    expected_columns = len(headers)

                    if DEBUG:
                        print(
                            f"[DEBUG] Cabecera inicial en línea "
                            f"{numero_fila}: {expected_columns} columnas"
                        )
                else:
                    if DEBUG:
                        print(
                            f"[DEBUG] Footer final ignorado en línea "
                            f"{numero_fila}: {len(row)} columnas"
                        )
                    break

                continue

            if headers is None:
                continue

            if len(row) < expected_columns:
                row.extend([""] * (expected_columns - len(row)))

            elif len(row) > expected_columns:
                if len(row) == expected_columns + 1 and row[-1] == "":
                    row = row[:-1]
                else:
                    if DEBUG:
                        print(
                            f"[WARN] Línea {numero_fila}: {len(row)} columnas; "
                            f"se esperaban {expected_columns}. Se recorta."
                        )
                    row = row[:expected_columns]

            data_rows.append(row)

    if headers is None:
        raise ValueError("No se encontró ninguna cabecera válida en el CSV.")

    df = pd.DataFrame(data_rows, columns=headers)

    if DEBUG:
        print(
            f"[DEBUG] Resultado CSV: "
            f"{len(df)} filas x {len(df.columns)} columnas"
        )

    return df


def _prepare_time_window(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Aplica el recorte temporal porcentual y devuelve su trazabilidad."""
    info = {
        "activo": False,
        "porcentaje_inicio": 0.0,
        "porcentaje_final": 0.0,
        "porcentaje_analizado": 100.0,
        "duracion_captura_seg": None,
        "duracion_analizada_seg": None,
        "inicio_captura": None,
        "fin_captura": None,
        "inicio_analisis": None,
        "fin_analisis": None,
        "muestras_originales": 0,
        "muestras_analizadas": 0,
    }

    time_col = next((c for c in ("Time", "Hora", "Tiempo") if c in df.columns), None)

    if time_col is None:
        info["motivo"] = "No existe columna temporal ('Time' / 'Hora')."
        info["muestras_originales"] = len(df)
        info["muestras_analizadas"] = len(df)
        return df, info

    tiempos = pd.to_timedelta(df[time_col], errors="coerce")
    validos = tiempos.notna()

    df = df.loc[validos].copy()
    tiempos = tiempos.loc[validos]
    info["muestras_originales"] = len(df)

    if df.empty:
        info["muestras_analizadas"] = 0
        info["motivo"] = "No existen tiempos válidos."
        return df, info

    inicio = tiempos.iloc[0]
    fin = tiempos.iloc[-1]
    duracion = fin - inicio

    info["duracion_captura_seg"] = duracion.total_seconds()
    info["inicio_captura"] = str(inicio)
    info["fin_captura"] = str(fin)

    if not CAPTURA.get("activar_recorte", False):
        info["muestras_analizadas"] = len(df)
        info["duracion_analizada_seg"] = duracion.total_seconds()
        info["inicio_analisis"] = str(inicio)
        info["fin_analisis"] = str(fin)
        info["motivo"] = "Recorte temporal desactivado."
        return df, info

    porcentaje_inicio = float(CAPTURA.get("porcentaje_inicio", 0.0))
    porcentaje_final = float(CAPTURA.get("porcentaje_final", 0.0))

    if porcentaje_inicio < 0 or porcentaje_final < 0:
        raise ValueError("Los porcentajes de recorte no pueden ser negativos.")
    if porcentaje_inicio + porcentaje_final >= 100:
        raise ValueError(
            "La suma de los porcentajes de recorte debe ser inferior al 100 %."
        )

    inicio_analisis = inicio + duracion * (porcentaje_inicio / 100.0)
    fin_analisis = fin - duracion * (porcentaje_final / 100.0)

    seleccion = (tiempos >= inicio_analisis) & (tiempos <= fin_analisis)
    resultado = df.loc[seleccion].copy()

    duracion_analizada = fin_analisis - inicio_analisis

    info.update({
        "activo": True,
        "porcentaje_inicio": porcentaje_inicio,
        "porcentaje_final": porcentaje_final,
        "porcentaje_analizado": 100.0 - porcentaje_inicio - porcentaje_final,
        "duracion_analizada_seg": duracion_analizada.total_seconds(),
        "inicio_analisis": str(inicio_analisis),
        "fin_analisis": str(fin_analisis),
        "muestras_analizadas": len(resultado),
    })

    return resultado, info


def _to_numeric_series(serie: pd.Series) -> pd.Series:
    """Convierte una serie de HWiNFO a valores numéricos de forma uniforme."""
    raw = (
        serie.astype(str)
        .str.replace(",", ".", regex=False)
        .str.strip()
    )
    return pd.to_numeric(raw, errors="coerce")


def _to_yes_no_series(serie: pd.Series) -> pd.Series:
    """Convierte indicadores Yes/No a 1/0 y conserva desconocidos como NaN."""
    normalized = serie.astype(str).str.strip().str.casefold()
    values = {
        "yes": 1.0,
        "sí": 1.0,
        "si": 1.0,
        "true": 1.0,
        "1": 1.0,
        "no": 0.0,
        "false": 0.0,
        "0": 0.0,
    }
    return normalized.map(values)


def _normalizar_unidad_vram(serie: pd.Series, encabezado: str) -> pd.Series:
    """Alinea VRAM con la capacidad en MB; descarta unidades ambiguas."""
    header = str(encabezado or "").strip().casefold()
    match = re.search(r"\[\s*(mib|mb|gib|gb)\s*\]", header)
    unit = match.group(1) if match else None

    if unit in {"mb", "mib"} or header == "vram_mb":
        return serie

    if unit == "gib":
        return serie * 1024.0

    # GB puede representar unidades decimales o binarias según el exportador.
    # Sin metadatos adicionales no se convierte ni se compara con capacidad MB.
    print(
        "[!] Unidad de VRAM ausente o ambigua en "
        f"'{encabezado}'. Se excluirá del análisis de capacidad."
    )
    return pd.Series(float("nan"), index=serie.index, dtype=float)


def load_telemetry(
    file_path: Path,
    return_resolver: bool = False,
) -> tuple[dict, SensorResolver] | dict:
    """Carga el CSV y devuelve las métricas seleccionadas por SensorResolver."""
    df = read_csv(file_path)

    print(f"[*] CSV cargado: {len(df)} muestras, {len(df.columns)} columnas")

    # La captura completa se conserva para análisis temporal. El DataFrame
    # recortado continúa siendo la fuente de las estadísticas globales.
    df_completo = df.copy()
    time_col = next((c for c in ("Time", "Hora", "Tiempo") if c in df_completo.columns), None)
    tiempos_completos = (
        pd.to_timedelta(df_completo[time_col], errors="coerce").tolist()
        if time_col is not None
        else []
    )

    df, captura_info = _prepare_time_window(df)

    print(f"[*] Muestras analizadas: {len(df)}")

    if captura_info.get("inicio_analisis") is not None:
        captura_info["_inicio_analisis_dt"] = pd.to_timedelta(
            captura_info["inicio_analisis"], errors="coerce"
        )
    if captura_info.get("fin_analisis") is not None:
        captura_info["_fin_analisis_dt"] = pd.to_timedelta(
            captura_info["fin_analisis"], errors="coerce"
        )

    data = {
        "_captura": captura_info,
        "_temporal_completa": {
            "time": tiempos_completos,
        },
        "_sensores_seleccionados": {},
    }

    column_index = build_column_index(df.columns)
    resolver = SensorResolver(df.columns.tolist(), column_index)

    for clave, aliases in COLUMN_ALIASES.items():
        serie = resolver.get_series(df, clave, aliases)

        if serie is None:
            ambiguous = resolver.get_ambiguous().get(clave)
            if ambiguous:
                opciones = ", ".join(
                    f"#{item['position']} {item['column']}"
                    for item in ambiguous
                )
                print(
                    f"[!] Aviso: La columna de '{clave}' es ambigua "
                    f"({opciones}). El sensor queda sin datos."
                )
            else:
                print(
                    f"[!] Aviso: No se encontró columna para '{clave}'. "
                    "El sensor queda sin datos."
                )
            if clave != "ssd_read_rate":
                data[clave] = [float("nan")] * len(df)
            continue

        if isinstance(serie, pd.DataFrame):
            if DEBUG:
                print(
                    f"[!] {clave}: {len(serie.columns)} columnas duplicadas: "
                    f"{serie.columns.tolist()}"
                )
            serie = serie.iloc[:, 0]

        if clave == "cpu_prochot":
            serie = _to_yes_no_series(serie)
        else:
            serie = _to_numeric_series(serie)

        if clave == "vram_used":
            selected_sensor = resolver.get_selected().get(clave, {})
            serie = _normalizar_unidad_vram(
                serie,
                selected_sensor.get("column", ""),
            )

        # La tasa de lectura SSD se conserva solo para el análisis temporal;
        # no se añade a los datos del periodo analizado ni a sus estadísticas.
        if clave != "ssd_read_rate":
            data[clave] = serie.tolist()

    # Estas señales se extraen de las mismas filas originales y en el mismo
    # orden. Se reutiliza la posición ya seleccionada por SensorResolver, sin
    # repetir la resolución ni aplicar el recorte estadístico.
    seleccionados = resolver.get_selected()
    data["_sensores_seleccionados"] = seleccionados
    temporal_keys = (
        "fps",
        "frametime",
        "frametime_p99",
        "ssd_read_rate",
        "gpu_effective_clock",
        "cpu_busy",
        "cpu_wait",
        "gpu_busy",
        "gpu_wait",
        "cpu_thread_usage",
    )
    for clave in temporal_keys:
        sensor = seleccionados.get(clave)
        if sensor is None:
            valores_completos = [float("nan")] * len(df_completo)
        else:
            serie_completa = df_completo.iloc[:, sensor["position"]]
            valores_completos = _to_numeric_series(serie_completa).tolist()
        data["_temporal_completa"][clave] = valores_completos

    p99_values = data["_temporal_completa"].get("frametime_p99", [])
    has_p99 = False
    for value in p99_values:
        try:
            if math.isfinite(float(value)):
                has_p99 = True
                break
        except (TypeError, ValueError, OverflowError):
            continue
    captura_info["sensor_eventos_temporales"] = (
        "Frame Time Presented (99%) [ms]"
        if has_p99
        else "Frame Time Presented (avg) [ms]"
    )

    if return_resolver:
        return data, resolver

    return data
