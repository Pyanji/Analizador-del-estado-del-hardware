"""Generación de Evidencias a partir de la Información Derivada.

Una Evidencia representa un único hecho objetivo, verificable y trazable.
Este módulo no formula hipótesis, no evalúa hipótesis, no diagnostica y no
establece causalidad.
"""

from __future__ import annotations

import math


# ---------------------------------------------------------------------------
# Contrato mínimo
# ---------------------------------------------------------------------------


def _evidencia(id_evidencia: str, tipo: str, contenido, origen: str, contexto=None):
    """Construye una Evidencia individual conforme a SPEC-0003."""
    return {
        "id": id_evidencia,
        "tipo": tipo,
        "contenido": contenido,
        "origen": [origen],
        "contexto": contexto or {},
    }


def _es_numero(valor) -> bool:
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
    )


def _crear_si_disponible(
    salida: dict,
    id_evidencia: str,
    tipo: str,
    stats: dict,
    clave: str,
    estadistico: str,
    unidad: str,
):
    """Añade una Evidencia si existe un estadístico numérico válido."""
    sensor = stats.get(clave)
    if not isinstance(sensor, dict):
        return

    valor = sensor.get(estadistico)
    if not _es_numero(valor):
        return

    salida[id_evidencia] = _evidencia(
        id_evidencia,
        tipo,
        {"valor": float(valor), "unidad": unidad, "estadistico": estadistico},
        f"statistics.{clave}.{estadistico}",
        {
            "sensor": clave,
            "muestras_validas": sensor.get("valid_samples"),
            "muestras_totales": sensor.get("total_samples"),
            "cobertura_pct": sensor.get("coverage_pct"),
        },
    )


# ---------------------------------------------------------------------------
# FPS
# ---------------------------------------------------------------------------


def _evidencias_fps(stats: dict, salida: dict):
    # No se genera FPS máximo: el valor máximo observado no constituye una
    # referencia válida para el rendimiento esperado, que depende de la
    # configuración/elección del usuario.
    for estadistico, sufijo in (
        ("avg", "AVG"),
        ("min", "MIN"),
    ):
        _crear_si_disponible(
            salida,
            f"E-FPS-{sufijo}",
            "FPS",
            stats,
            "fps",
            estadistico,
            "FPS",
        )


# ---------------------------------------------------------------------------
# Frame Time
# ---------------------------------------------------------------------------


def _evidencias_frametime(stats: dict, salida: dict):
    for estadistico, sufijo in (
        ("avg", "AVG"),
        ("max", "MAX"),
        ("p95", "P95"),
        ("p99", "P99"),
    ):
        _crear_si_disponible(
            salida,
            f"E-FRAMETIME-{sufijo}",
            "FRAMETIME",
            stats,
            "frametime",
            estadistico,
            "ms",
        )


# ---------------------------------------------------------------------------
# CPU
# ---------------------------------------------------------------------------


def _evidencias_cpu(stats: dict, salida: dict):
    for clave, unidad, sufijos in (
        (
            "cpu_usage",
            "%",
            (("avg", "USAGE-AVG"), ("p95", "USAGE-P95"), ("max", "USAGE-MAX")),
        ),
        (("cpu_busy"), "ms", (("avg", "BUSY-AVG"),)),
        (
            "cpu_temp",
            "°C",
            (("avg", "TEMP-AVG"), ("p95", "TEMP-P95"), ("max", "TEMP-MAX")),
        ),
        (
            "cpu_clock",
            "MHz",
            (("avg", "CLOCK-AVG"), ("p95", "CLOCK-P95")),
        ),
        (
            "cpu_effective_clock",
            "MHz",
            (("avg", "EFFECTIVE-CLOCK-AVG"),),
        ),
        (
            "cpu_thread_usage",
            "%",
            (("avg", "THREAD-USAGE-AVG"), ("p95", "THREAD-USAGE-P95"), ("max", "THREAD-USAGE-MAX")),
        ),
    ):
        for estadistico, sufijo in sufijos:
            _crear_si_disponible(
                salida,
                f"E-CPU-{sufijo}",
                "CPU",
                stats,
                clave,
                estadistico,
                unidad,
            )

    prochot = stats.get("cpu_prochot")
    if isinstance(prochot, dict):
        values = prochot.get("array")
        if values is not None:
            valid = [float(value) for value in values if _es_numero(value)]
            if valid:
                active_samples = sum(value >= 0.5 for value in valid)
                salida["E-CPU-PROCHOT-ACTIVE-SAMPLES"] = _evidencia(
                    "E-CPU-PROCHOT-ACTIVE-SAMPLES",
                    "CPU_STATUS",
                    {
                        "valor": int(active_samples),
                        "unidad": "muestras",
                        "estadistico": "recuento_activo",
                    },
                    "statistics.cpu_prochot.array",
                    {
                        "muestras_validas": len(valid),
                        "muestras_totales": prochot.get("total_samples"),
                        "cobertura_pct": prochot.get("coverage_pct"),
                        "porcentaje_muestras_activas": (
                            100.0 * active_samples / len(valid)
                        ),
                    },
                )


# ---------------------------------------------------------------------------
# GPU
# ---------------------------------------------------------------------------


def _evidencias_gpu(stats: dict, salida: dict):
    for clave, unidad, sufijos in (
        (
            "gpu_usage",
            "%",
            (("avg", "USAGE-AVG"), ("p95", "USAGE-P95"), ("max", "USAGE-MAX")),
        ),
        (("gpu_busy"), "ms", (("avg", "BUSY-AVG"),)),
        (
            "gpu_temp",
            "°C",
            (("avg", "EDGE-TEMP-AVG"), ("p95", "EDGE-TEMP-P95"), ("max", "EDGE-TEMP-MAX")),
        ),
        (
            "gpu_hotspot_temp",
            "°C",
            (
                ("avg", "HOTSPOT-TEMP-AVG"),
                ("p95", "HOTSPOT-TEMP-P95"),
                ("max", "HOTSPOT-TEMP-MAX"),
            ),
        ),
        (
            "gpu_clock",
            "MHz",
            (("avg", "CLOCK-AVG"), ("p95", "CLOCK-P95")),
        ),
        (
            "gpu_effective_clock",
            "MHz",
            (("avg", "EFFECTIVE-CLOCK-AVG"),),
        ),
        (
            "gpu_thermal_limit_usage",
            "%",
            (("max", "THERMAL-LIMIT-USAGE-MAX"),),
        ),
        (
            "gpu_hotspot_thermal_limit_usage",
            "%",
            (("max", "HOTSPOT-LIMIT-USAGE-MAX"),),
        ),
        (
            "gpu_memory_thermal_limit_usage",
            "%",
            (("max", "MEMORY-THERMAL-LIMIT-USAGE-MAX"),),
        ),
    ):
        for estadistico, sufijo in sufijos:
            _crear_si_disponible(
                salida,
                f"E-GPU-{sufijo}",
                "GPU",
                stats,
                clave,
                estadistico,
                unidad,
            )


# ---------------------------------------------------------------------------
# Memoria
# ---------------------------------------------------------------------------


def _evidencias_memoria(stats: dict, salida: dict):
    for clave, tipo, unidad, prefijo in (
        ("ram_used", "RAM", "MB", "E-RAM-USED"),
        ("vram_used", "VRAM", "MB", "E-VRAM-USED"),
    ):
        for estadistico, sufijo in (
            ("avg", "AVG"),
            ("p95", "P95"),
            ("max", "MAX"),
        ):
            _crear_si_disponible(
                salida,
                f"{prefijo}-{sufijo}",
                tipo,
                stats,
                clave,
                estadistico,
                unidad,
            )

    for estadistico, sufijo in (("p05", "P05"), ("min", "MIN")):
        _crear_si_disponible(
            salida,
            f"E-RAM-AVAILABLE-{sufijo}",
            "RAM_HEADROOM",
            stats,
            "physical_memory_available",
            estadistico,
            "MB",
        )

    commit = stats.get("memory_commit")
    if not isinstance(commit, dict):
        return

    peak_usage_pct = commit.get("peak_usage_pct")
    if not _es_numero(peak_usage_pct):
        return

    contexto = {
        "peak_committed_mb": commit.get("peak_committed_mb"),
        "commit_limit_at_peak_mb": commit.get("commit_limit_at_peak_mb"),
        "available_at_peak_mb": commit.get("available_at_peak_mb"),
        "physical_memory_available_at_peak_mb": commit.get(
            "physical_memory_available_at_peak_mb"
        ),
        "minimum_available_mb": commit.get("minimum_available_mb"),
        "valid_samples": commit.get("valid_samples"),
        "total_samples": commit.get("total_samples"),
        "coverage_pct": commit.get("coverage_pct"),
    }
    contexto = {
        key: value
        for key, value in contexto.items()
        if _es_numero(value)
    }
    salida["E-MEMORY-COMMIT-PEAK-USAGE-PCT"] = _evidencia(
        "E-MEMORY-COMMIT-PEAK-USAGE-PCT",
        "MEMORY_COMMIT",
        {
            "valor": float(peak_usage_pct),
            "unidad": "%",
            "estadistico": "peak_usage_pct",
        },
        "statistics.memory_commit.peak_usage_pct",
        contexto,
    )

    p95_usage_pct = commit.get("p95_usage_pct")
    if _es_numero(p95_usage_pct):
        salida["E-MEMORY-COMMIT-P95-USAGE-PCT"] = _evidencia(
            "E-MEMORY-COMMIT-P95-USAGE-PCT",
            "MEMORY_COMMIT",
            {
                "valor": float(p95_usage_pct),
                "unidad": "%",
                "estadistico": "p95_usage_pct",
            },
            "statistics.memory_commit.p95_usage_pct",
            contexto,
        )


def _evidencia_cpu_tjunction_prochot(data, parametros, salida):
    """Cuenta coincidencias por muestra entre Tjunction y IA: PROCHOT."""
    parametro = parametros.get("CPU_TJUNCTION_LIMIT")
    if (
        not isinstance(parametro, dict)
        or parametro.get("status") != "RESUELTO"
        or not _es_numero(parametro.get("value"))
    ):
        return

    temperatures = data.get("cpu_temp") if isinstance(data, dict) else None
    prochot = data.get("cpu_prochot") if isinstance(data, dict) else None
    if not isinstance(temperatures, (list, tuple)) or not isinstance(
        prochot, (list, tuple)
    ) or not temperatures or len(temperatures) != len(prochot):
        return

    limit = float(parametro["value"])
    valid_pairs = [
        (float(temperature), float(flag))
        for temperature, flag in zip(temperatures, prochot)
        if _es_numero(temperature) and _es_numero(flag)
    ]
    if not valid_pairs:
        return

    coincident = sum(
        temperature >= limit and flag >= 0.5
        for temperature, flag in valid_pairs
    )
    total_samples = len(temperatures)
    valid_samples = len(valid_pairs)
    salida["E-CPU-TJUNCTION-PROCHOT-COINCIDENT-SAMPLES"] = _evidencia(
        "E-CPU-TJUNCTION-PROCHOT-COINCIDENT-SAMPLES",
        "CPU_STATUS",
        {
            "valor": int(coincident),
            "unidad": "muestras",
            "estadistico": "coincidencias_por_muestra",
        },
        (
            "statistics.cpu_temp.array + statistics.cpu_prochot.array; "
            "parameters.CPU_TJUNCTION_LIMIT"
        ),
        {
            "limite_tjunction_c": limit,
            "muestras_validas": valid_samples,
            "muestras_totales": total_samples,
            "cobertura_pct": 100.0 * valid_samples / total_samples,
            "porcentaje_muestras_coincidentes": (
                100.0 * coincident / valid_samples
            ),
            "indicador": "IA: PROCHOT",
        },
    )


# ---------------------------------------------------------------------------
# Sistema
# ---------------------------------------------------------------------------


def _evidencias_sistema(stats: dict, salida: dict):
    for clave, tipo, unidad, prefijo in (
        ("vrm_temp", "VRM", "°C", "E-VRM-TEMP"),
        ("ssd_temp", "SSD", "°C", "E-SSD-TEMP"),
        ("ssd_temp_2", "DISK", "°C", "E-DISK-TEMP-2"),
        ("ssd_temp_3", "DISK", "°C", "E-DISK-TEMP-3"),
    ):
        for estadistico, sufijo in (
            ("avg", "AVG"),
            ("p95", "P95"),
            ("max", "MAX"),
        ):
            _crear_si_disponible(
                salida,
                f"{prefijo}-{sufijo}",
                tipo,
                stats,
                clave,
                estadistico,
                unidad,
            )


# ---------------------------------------------------------------------------
# Parámetros de referencia resueltos
# ---------------------------------------------------------------------------


_PARAMETROS_EVIDENCIA = (
    ("CPU_TJUNCTION_LIMIT", "E-CPU-TJUNCTION-LIMIT", "CPU", "°C"),
    ("GPU_EDGE_LIMIT", "E-GPU-EDGE-LIMIT", "GPU", "°C"),
    ("GPU_HOTSPOT_LIMIT", "E-GPU-HOTSPOT-LIMIT", "GPU", "°C"),
    ("RAM_CAPACITY", "E-RAM-CAPACITY", "RAM", "MB"),
    ("VRAM_CAPACITY", "E-VRAM-CAPACITY", "VRAM", "MB"),
    ("REFRESH_RATE", "E-REFRESH-RATE", "FPS", "Hz"),
)


def _evidencias_parametros(parametros: dict | None, salida: dict):
    """Representa como Evidencia los parámetros de referencia ya resueltos.

    Este módulo no resuelve parámetros ni interpreta su significado. Solo
    incorpora valores que ya han sido resueltos por config.py y conserva su
    trazabilidad.
    """
    if not isinstance(parametros, dict):
        return

    for nombre, id_evidencia, tipo, unidad_esperada in _PARAMETROS_EVIDENCIA:
        parametro = parametros.get(nombre)
        if not isinstance(parametro, dict):
            continue

        if parametro.get("status") != "RESUELTO":
            continue

        valor = parametro.get("value")
        if not _es_numero(valor):
            continue

        unidad = parametro.get("unit") or unidad_esperada

        contenido = {
            "valor": float(valor),
            "unidad": unidad,
            "parametro": nombre,
        }

        contexto = {
            "identificador_parametro": parametro.get("identificador", nombre),
            "descripcion_parametro": parametro.get("descripcion"),
            "dependencia": parametro.get("dependencia"),
            "origen_parametro": parametro.get("origen"),
            "aplicabilidad": parametro.get("aplicabilidad"),
            "source_type": parametro.get("source_type"),
            "source": parametro.get("source"),
            "source_url": parametro.get("source_url"),
            "derivation_method": parametro.get("derivation_method"),
            "sample_count": parametro.get("sample_count"),
            "estimate_mean": parametro.get("estimate_mean"),
            "estimate_std": parametro.get("estimate_std"),
            "hardware_match": parametro.get("hardware_match"),
            "fuente_hardware": parametro.get("fuente_hardware"),
        }

        # Se eliminan valores ausentes para no fabricar metadatos.
        contexto = {k: v for k, v in contexto.items() if v is not None}

        salida[id_evidencia] = _evidencia(
            id_evidencia,
            tipo,
            contenido,
            f"parameters.{nombre}",
            contexto,
        )


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------


def extraer_evidencias(
    data: dict,
    stats: dict,
    workload=None,
    parametros: dict | None = None,
):
    """Genera el conjunto de Evidencias objetivas disponibles.

    ``data`` permite contar coincidencias muestra a muestra entre temperatura
    y PROCHOT. No se utiliza para inferir la causa de la coincidencia.

    ``parametros`` contiene valores de referencia ya resueltos por
    ``config.py``. Este módulo no los calcula ni los compara con telemetría.
    """
    del workload

    evidencias = {}

    _evidencias_fps(stats, evidencias)
    _evidencias_frametime(stats, evidencias)
    _evidencias_cpu(stats, evidencias)
    _evidencias_gpu(stats, evidencias)
    _evidencias_memoria(stats, evidencias)
    _evidencias_sistema(stats, evidencias)
    _evidencias_parametros(parametros, evidencias)
    _evidencia_cpu_tjunction_prochot(data, parametros or {}, evidencias)

    return evidencias
