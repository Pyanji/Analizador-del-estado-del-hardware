"""Clasificación de episodios por firma temporal R-0011.

La firma se contrastó con dos capturas anotadas: estuvo presente cerca de los
13 clics C.T. y no apareció dentro de las 7 estancias S.T. Cuatro episodios
adicionales con la firma no tenían marca C.T.; su actividad de origen queda
sin determinar. La coincidencia describe compatibilidad con carga/transición,
no identifica por sí sola la acción del usuario ni establece causalidad.
"""

from __future__ import annotations

import math

import numpy as np


R0011_VERSION = "2.1.0"
TRANSITION_MIN_SAMPLES = 2
FPS_MIN = 5.0
FPS_MAX = 12.0
FRAME_TIME_MIN_MS = 80.0
FRAME_TIME_MAX_MS = 130.0
CPU_BUSY_MIN_MS = 70.0
GPU_BUSY_MAX_MS = 20.0


def _finite_float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _time_seconds(value):
    if value is None:
        return None
    try:
        seconds = float(value.total_seconds())
    except (AttributeError, TypeError, ValueError):
        return None
    return seconds if math.isfinite(seconds) else None


def _percentile(values, percentile):
    valid = [_finite_float(value) for value in values]
    valid = [value for value in valid if value is not None]
    if not valid:
        return None
    return float(np.percentile(np.asarray(valid, dtype=float), percentile))


def _median(values):
    return _percentile(values, 50)


def _empty_result(event, reason):
    return {
        "regla": "R-0011",
        "version": R0011_VERSION,
        "evento_id": event.get("id"),
        "inicio": event.get("inicio"),
        "fin": event.get("fin"),
        "duracion_seg": _finite_float(event.get("duracion_seg")),
        "resultado": "NO_EVALUABLE",
        "motivos": [reason],
        "criterios": {},
        "ventanas": {},
        "telemetria_transicion": {},
    }


def clasificar_r0011(eventos, temporal_completa):
    """Marca episodios cuya telemetría coincide con la firma R-0011.

    La firma requiere simultáneamente FPS y frametime en torno a 10 FPS / 100
    ms, CPU Busy alto, GPU Busy bajo y GPU Wait mayor que GPU Busy. Se exigen
    dos muestras válidas por señal para no clasificar un pico aislado. La
    validación con C.T./S.T. respalda esta firma en esos casos anotados; los
    episodios compatibles sin anotación siguen sin atribución confirmada.
    """
    if not isinstance(eventos, list):
        return []

    temporal_completa = temporal_completa if isinstance(temporal_completa, dict) else {}
    times = temporal_completa.get("time")
    signal_keys = ("fps", "frametime", "cpu_busy", "gpu_busy", "gpu_wait")
    signals = {key: temporal_completa.get(key) for key in signal_keys}
    arrays = (times, *signals.values())
    arrays_valid = all(
        isinstance(values, (list, tuple, np.ndarray)) for values in arrays
    )
    lengths_match = arrays_valid and all(len(values) == len(times) for values in signals.values())

    results = []
    for event in eventos:
        if not isinstance(event, dict):
            continue

        if not lengths_match:
            results.append(_empty_result(event, "SERIES_TEMPORALES_AUSENTES_O_DESALINEADAS"))
            continue

        start = _time_seconds(event.get("inicio"))
        end = _time_seconds(event.get("fin"))
        duration = _finite_float(event.get("duracion_seg"))
        if duration is None and start is not None and end is not None:
            duration = max(0.0, end - start)

        if start is None or end is None or duration is None:
            results.append(_empty_result(event, "TIEMPO_O_DURACION_INVALIDOS"))
            continue

        numeric_times = [_time_seconds(value) for value in times]
        transition_indices = [
            index for index, value in enumerate(numeric_times)
            if value is not None and start <= value <= end
        ]
        transition_values = {
            key: [
                _finite_float(signals[key][index])
                for index in transition_indices
                if _finite_float(signals[key][index]) is not None
            ]
            for key in signal_keys
        }
        medians = {
            key: _median(values)
            for key, values in transition_values.items()
        }

        missing = [
            f"MUESTRAS_INSUFICIENTES_{key.upper()}"
            for key, values in transition_values.items()
            if len(values) < TRANSITION_MIN_SAMPLES
        ]
        checks = {
            "fps": medians["fps"] is not None and FPS_MIN <= medians["fps"] <= FPS_MAX,
            "frametime": medians["frametime"] is not None and FRAME_TIME_MIN_MS <= medians["frametime"] <= FRAME_TIME_MAX_MS,
            "cpu_busy": medians["cpu_busy"] is not None and medians["cpu_busy"] >= CPU_BUSY_MIN_MS,
            "gpu_busy": medians["gpu_busy"] is not None and medians["gpu_busy"] <= GPU_BUSY_MAX_MS,
            "gpu_wait": (
                medians["gpu_wait"] is not None
                and medians["gpu_busy"] is not None
                and medians["gpu_wait"] > medians["gpu_busy"]
            ),
        }

        reasons = list(missing)
        if not missing:
            reason_by_signal = {
                "fps": "FPS_MEDIANO_FUERA_DE_5_A_12",
                "frametime": "FRAME_TIME_MEDIANO_FUERA_DE_80_A_130_MS",
                "cpu_busy": "CPU_BUSY_MEDIANO_INFERIOR_A_70_MS",
                "gpu_busy": "GPU_BUSY_MEDIANO_SUPERIOR_A_20_MS",
                "gpu_wait": "GPU_WAIT_NO_SUPERA_GPU_BUSY",
            }
            reasons.extend(
                reason_by_signal[key] for key, passed in checks.items() if not passed
            )
        result = "NO_EVALUABLE" if missing else (
            "TRANSICION_CARGA" if all(checks.values()) else "NO_CLASIFICADO"
        )

        results.append({
            "regla": "R-0011",
            "version": R0011_VERSION,
            "evento_id": event.get("id"),
            "inicio": event.get("inicio"),
            "fin": event.get("fin"),
            "duracion_seg": duration,
            "resultado": result,
            "motivos": reasons,
            "criterios": {
                "muestras_minimas_por_senal": TRANSITION_MIN_SAMPLES,
                "fps_rango": [FPS_MIN, FPS_MAX],
                "frametime_rango_ms": [FRAME_TIME_MIN_MS, FRAME_TIME_MAX_MS],
                "cpu_busy_min_ms": CPU_BUSY_MIN_MS,
                "gpu_busy_max_ms": GPU_BUSY_MAX_MS,
                "gpu_wait_supera_gpu_busy": True,
                "cumple": checks if not missing else None,
            },
            "ventanas": {
                "transicion_inicio": start,
                "transicion_fin": end,
                "muestras_transicion": len(transition_indices),
            },
            "telemetria_transicion": {
                "fps_mediana": medians["fps"],
                "frametime_mediana_ms": medians["frametime"],
                "cpu_busy_mediana_ms": medians["cpu_busy"],
                "gpu_busy_mediana_ms": medians["gpu_busy"],
                "gpu_wait_mediana_ms": medians["gpu_wait"],
            },
        })

    return results
