"""Cálculo estadístico de la telemetría y referencias derivadas.

La clave ``fps`` conserva la medición FPS seleccionada de HWiNFO.
Las métricas CapFrameX no se reconstruyen a partir de ``Frame Time Presented
(avg)`` porque HWiNFO exporta ese dato como una agregación por muestra de
telemetría y no como la secuencia individual de tiempos entre frames.
"""

import numpy as np

EMPTY_STATS = {
    "min": None,
    "avg": None,
    "median": None,
    "max": None,
    "p05": None,
    "p95": None,
    "p99": None,
    "std": None,
    "cv": None,
    "valid_samples": 0,
    "total_samples": 0,
    "coverage_pct": None,
    "array": np.array([], dtype=float),
}


def calcular_estadisticas(data: dict):
    stats = {}

    for clave, valores in data.items():

        # Las claves internas que comienzan por '_' contienen metadatos de
        # la captura y no forman parte de la telemetría numérica.
        if clave.startswith("_"):
            continue

        raw = np.asarray(valores, dtype=float).reshape(-1)
        total_samples = int(raw.size)
        clean = raw[np.isfinite(raw)]
        valid_samples = int(clean.size)
        coverage_pct = (
            100.0 * valid_samples / total_samples
            if total_samples
            else None
        )

        if clean.size == 0:
            sensor_stats = EMPTY_STATS.copy()
            sensor_stats.update({
                "valid_samples": valid_samples,
                "total_samples": total_samples,
                "coverage_pct": coverage_pct,
            })
            stats[clave] = sensor_stats
            continue

        mean = np.mean(clean)
        std = np.std(clean)

        s = EMPTY_STATS.copy()

        s.update({
            "min": float(np.min(clean)),
            "avg": float(mean),
            "median": float(np.median(clean)),
            "max": float(np.max(clean)),
            "p05": float(np.percentile(clean, 5)),
            "p95": float(np.percentile(clean, 95)),
            "p99": float(np.percentile(clean, 99)),
            "std": float(std),
            "cv": float((std / mean) * 100) if mean > 0 else 0.0,
            "valid_samples": valid_samples,
            "total_samples": total_samples,
            "coverage_pct": coverage_pct,
            "array": clean,
        })

        stats[clave] = s

    stats["memory_commit"] = _calcular_memoria_comprometida(data)

    # ------------------------------------------------------------------
    # No se calcula aquí una métrica CapFrameX a partir de Frame Time.
    #
    # HWiNFO exporta "Frame Time Presented (avg)" como un valor agregado
    # por muestra de telemetría. CapFrameX, en cambio, calcula sus métricas
    # sobre la secuencia de Frame Times individuales de cada frame. Por tanto,
    # aplicar n * 1000 / sum(Frame Time) a esta columna agregada no reproduce
    # la metodología de CapFrameX y puede producir un FPS medio engañoso.
    # La medición FPS de HWiNFO se conserva como referencia directa.
    # ------------------------------------------------------------------

    return stats


def _calcular_memoria_comprometida(data: dict):
    """Resume el compromiso y su margen usando muestras temporalmente alineadas."""
    try:
        committed = np.asarray(
            data.get("virtual_memory_committed", []), dtype=float
        ).reshape(-1)
        available = np.asarray(
            data.get("virtual_memory_available", []), dtype=float
        ).reshape(-1)
        physical_available = np.asarray(
            data.get("physical_memory_available", []), dtype=float
        ).reshape(-1)
    except (TypeError, ValueError, OverflowError):
        return {}

    if committed.size == 0 or committed.size != available.size:
        return {}

    total_samples = int(committed.size)
    valid = (
        np.isfinite(committed)
        & np.isfinite(available)
        & (committed >= 0)
        & (available >= 0)
        & ((committed + available) > 0)
    )
    valid_samples = int(np.count_nonzero(valid))
    if valid_samples == 0:
        return {
            "valid_samples": 0,
            "total_samples": total_samples,
            "coverage_pct": 0.0,
        }

    committed = committed[valid]
    available = available[valid]
    commit_limit = committed + available
    usage_pct = committed / commit_limit * 100.0
    peak_index = int(np.argmax(usage_pct))
    original_peak_index = int(np.flatnonzero(valid)[peak_index])
    physical_available_at_peak = None
    if (
        physical_available.size == total_samples
        and np.isfinite(physical_available[original_peak_index])
        and physical_available[original_peak_index] >= 0
    ):
        physical_available_at_peak = float(
            physical_available[original_peak_index]
        )

    result = {
        "peak_committed_mb": float(committed[peak_index]),
        "commit_limit_at_peak_mb": float(commit_limit[peak_index]),
        "available_at_peak_mb": float(available[peak_index]),
        "peak_usage_pct": float(usage_pct[peak_index]),
        "p05_available_mb": float(np.percentile(available, 5)),
        "p95_committed_mb": float(np.percentile(committed, 95)),
        "p95_usage_pct": float(np.percentile(usage_pct, 95)),
        "minimum_available_mb": float(np.min(available)),
        "valid_samples": valid_samples,
        "total_samples": total_samples,
        "coverage_pct": 100.0 * valid_samples / total_samples,
    }
    if physical_available_at_peak is not None:
        result["physical_memory_available_at_peak_mb"] = (
            physical_available_at_peak
        )
    return result
