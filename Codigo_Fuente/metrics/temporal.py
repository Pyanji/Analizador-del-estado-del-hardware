"""Detección temporal mínima sobre la captura completa.

La capa temporal detecta condiciones observables y conserva su intervalo
original. No formula hipótesis, no evalúa causalidad y no diagnostica.

V2: Frame Time Presented (99%) por encima de 100 ms cuando el sensor existe;
usa Frame Time Presented (avg) como alternativa si el canal P99 no está disponible.
"""

from __future__ import annotations

from datetime import timedelta

import numpy as np


FRAME_TIME_THRESHOLD_MS = 100.0


def _to_float(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if np.isfinite(value) else None


def _relation_with_analysis(start, end, analysis_start, analysis_end):
    """Determina la relación del evento con el período estadístico analizado."""
    if analysis_start is None or analysis_end is None:
        return "NO_DETERMINADA"

    if end < analysis_start or start > analysis_end:
        return "FUERA"
    if start >= analysis_start and end <= analysis_end:
        return "DENTRO"
    if start < analysis_start and end <= analysis_end:
        return "ATRAVIESA_INICIO"
    if start >= analysis_start and end > analysis_end:
        return "ATRAVIESA_FIN"
    return "ATRAVIESA_AMBOS"


def _duration_seconds(start, end):
    return max(0.0, (end - start).total_seconds())


def _parse_time(value):
    if value is None:
        return None
    try:
        return value if hasattr(value, "total_seconds") else None
    except Exception:
        return None


def detectar_eventos_temporales(
    temporal: dict, captura: dict | None = None
) -> list | None:
    """Detecta eventos temporales V1 sobre la captura completa.

    La condición es deliberadamente concreta y objetiva:
    ``FRAME_TIME_*_ABOVE_100MS`` sobre P99 si está disponible, o sobre avg como
    alternativa. Cada muestra que satisface la condición
    pertenece al mismo evento mientras no aparezca una muestra posterior
    que deje de satisfacerla.

    Las muestras con valor no válido rompen el evento y se registran como
    ``INVALIDO`` en la calidad temporal del evento siguiente/no aplicable.
    La política V1 no rellena huecos ni interpola valores.
    """
    if not isinstance(temporal, dict):
        return None

    times = temporal.get("time")
    p99_values = temporal.get("frametime_p99")
    p99_available = isinstance(p99_values, list) and any(
        _to_float(value) is not None for value in p99_values
    )
    sensor_key = "frametime_p99" if p99_available else "frametime"
    values = temporal.get(sensor_key)
    if not isinstance(times, list) or not isinstance(values, list):
        return None
    if len(times) != len(values):
        return None

    n = min(len(times), len(values))
    if n == 0:
        return None

    analysis_start = None
    analysis_end = None
    if isinstance(captura, dict):
        analysis_start = captura.get("_inicio_analisis_dt")
        analysis_end = captura.get("_fin_analisis_dt")

    events = []
    current = None
    event_index = 0
    valid_samples = 0

    for i in range(n):
        t = _parse_time(times[i])
        value = _to_float(values[i])
        if t is not None and value is not None:
            valid_samples += 1

        qualifies = (
            t is not None
            and value is not None
            and value > FRAME_TIME_THRESHOLD_MS
        )

        if qualifies:
            if current is None:
                current = {
                    "indices": [i],
                    "times": [t],
                    "values": [value],
                    "context": _context_values(temporal, i),
                }
            else:
                current["indices"].append(i)
                current["times"].append(t)
                current["values"].append(value)
                _append_context(current["context"], temporal, i)
            continue

        if current is not None:
            events.append(_finalize_frame_time_event(
                current, event_index, analysis_start, analysis_end, sensor_key
            ))
            event_index += 1
            current = None

    if current is not None:
        events.append(_finalize_frame_time_event(
            current, event_index, analysis_start, analysis_end, sensor_key
        ))

    return events if valid_samples else None


_CONTEXT_SENSORS = {
    "cpu_busy": ("CPU Busy", "ms"),
    "cpu_wait": ("CPU Wait", "ms"),
    "gpu_busy": ("GPU Busy", "ms"),
    "gpu_wait": ("GPU Wait", "ms"),
    "cpu_thread_usage": ("Uso máximo de CPU/subproceso", "%"),
}


def _context_values(temporal, index):
    return {
        key: [value]
        for key in _CONTEXT_SENSORS
        if (value := _to_float(
            temporal.get(key, [])[index]
            if isinstance(temporal.get(key), list)
            and index < len(temporal[key])
            else None
        )) is not None
    }


def _append_context(context, temporal, index):
    for key, values in _context_values(temporal, index).items():
        context.setdefault(key, []).extend(values)


def _finalize_frame_time_event(
    current, event_index, analysis_start, analysis_end, sensor_key
):
    start = current["times"][0]
    end = current["times"][-1]
    frame_time_values = np.asarray(current["values"], dtype=float)

    # El intervalo temporal se expresa entre la primera y última muestra
    # observada. Para un único punto, la duración observada es 0 s.
    duration = _duration_seconds(start, end)

    context = {}
    for key, context_samples in current.get("context", {}).items():
        if context_samples:
            label, unit = _CONTEXT_SENSORS[key]
            context[key] = {
                "mediana": float(np.median(np.asarray(context_samples, dtype=float))),
                "muestras_validas": len(context_samples),
                "etiqueta": label,
                "unidad": unit,
            }

    is_p99 = sensor_key == "frametime_p99"
    sensor_label = (
        "Frame Time Presented (99%) [ms]"
        if is_p99
        else "Frame Time Presented (avg) [ms]"
    )

    return {
        "id": f"FT-EP-{event_index + 1:03d}",
        "tipo": "FRAME_TIME",
        "condicion": (
            "FRAME_TIME_P99_ABOVE_100MS"
            if is_p99
            else "FRAME_TIME_AVG_ABOVE_100MS"
        ),
        "inicio": start,
        "fin": end,
        "duracion_seg": float(duration),
        "muestras": int(len(frame_time_values)),
        "estadisticas": {
            "avg_ms": float(np.mean(frame_time_values)),
            "max_ms": float(np.max(frame_time_values)),
            "p95_ms": float(np.percentile(frame_time_values, 95)),
        },
        "contexto_sensores": context,
        "calidad_temporal": {
            "gaps": [],
            "invalidos": 0,
            "irregularidad_evaluada": False,
        },
        "periodo_analizado": _relation_with_analysis(
            start, end, analysis_start, analysis_end
        ),
        "origen_temporal": {
            "sensor": sensor_key,
            "columna_logica": sensor_label,
            "umbral_ms": FRAME_TIME_THRESHOLD_MS,
        },
    }


def preparar_temporal_desde_dataframe(df, resolver):
    """Extrae timestamps y Frame Time de un DataFrame completo."""
    serie = resolver.get_series(
        df,
        "frametime",
        [
            "frame time presented (avg) [ms]",
            "frame time presented",
            "frame time [ms]",
            "frame time",
        ],
    )

    if serie is None:
        valores = [None] * len(df)
    else:
        if hasattr(serie, "columns"):
            serie = serie.iloc[:, 0]
        valores = serie.tolist()

    tiempos = []
    for value in df["Time"].tolist() if "Time" in df.columns else []:
        try:
            # El loader ya trabaja con timedelta de pandas. Se conserva el
            # objeto temporal para poder compararlo sin perder precisión.
            import pandas as pd
            tiempos.append(pd.to_timedelta(value, errors="coerce"))
        except Exception:
            tiempos.append(None)

    return {
        "time": tiempos,
        "frametime": valores,
    }
