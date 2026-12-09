"""
metrics/workload.py

Caracteriza el tipo de carga a partir de la telemetría ya calculada.

Responsabilidad:
    - identificar características observables de la carga;
    - determinar qué familias de métricas son pertinentes.

No diagnostica problemas y no genera recomendaciones.
No utiliza el nombre del archivo ni nombres de juegos/programas.
"""

from __future__ import annotations

import math
from typing import Any


def _avg(stats: dict, key: str) -> float:
    value = stats.get(key, {}).get("avg", 0.0)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _p95(stats: dict, key: str) -> float:
    value = stats.get(key, {}).get("p95", 0.0)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _max(stats: dict, key: str) -> float:
    value = stats.get(key, {}).get("max", 0.0)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _present(data: dict, key: str) -> bool:
    values = data.get(key)
    if values is None:
        return False

    try:
        return any(math.isfinite(float(value)) for value in values)
    except (TypeError, ValueError, OverflowError):
        return False


def _interactive_signal(data: dict, stats: dict) -> bool:
    """
    Indica si existe una señal mínima de actividad gráfica interactiva.

    No pretende identificar un juego concreto. Solo comprueba que existen
    las métricas de presentación y que la GPU no está completamente inactiva.
    """
    if not (_present(data, "fps") and _present(data, "frametime")):
        return False

    gpu_avg = _avg(stats, "gpu_usage")
    gpu_p95 = _p95(stats, "gpu_usage")

    return gpu_avg >= 20.0 or gpu_p95 >= 50.0


def determinar_perfil_carga(data: dict, stats: dict) -> dict[str, Any]:
    """
    Determina el perfil observable de la carga.

    Umbrales deliberadamente conservadores:
        CPU sostenida: CPU media >= 70 % y P95 >= 85 %,
                       con GPU media < 30 %.
        GPU sostenida: GPU media >= 70 % y P95 >= 85 %.
        CPU+GPU:       ambas presentan carga sostenida.
        Interactiva:   existe señal gráfica y no domina una carga
                       puramente CPU sostenida.
        Mixta:         carga relevante sin patrón suficientemente claro.
        Indeterminada: datos insuficientes.

    Los umbrales son heurísticos de clasificación, no límites de hardware.
    """
    cpu_avg = _avg(stats, "cpu_usage")
    cpu_p95 = _p95(stats, "cpu_usage")
    gpu_avg = _avg(stats, "gpu_usage")
    gpu_p95 = _p95(stats, "gpu_usage")

    cpu_data = _present(data, "cpu_usage")
    gpu_data = _present(data, "gpu_usage")

    cpu_sostenida = (
        cpu_data
        and cpu_avg >= 70.0
        and cpu_p95 >= 85.0
    )

    gpu_sostenida = (
        gpu_data
        and gpu_avg >= 70.0
        and gpu_p95 >= 85.0
    )

    carga_grafica = (
        gpu_data
        and (gpu_avg >= 40.0 or gpu_p95 >= 70.0)
    )

    senal_interactiva = _interactive_signal(data, stats)

    razones: list[str] = []

    if cpu_sostenida:
        razones.append(
            f"CPU con carga sostenida (media {cpu_avg:.1f} %, P95 {cpu_p95:.1f} %)."
        )

    if gpu_sostenida:
        razones.append(
            f"GPU con carga sostenida (media {gpu_avg:.1f} %, P95 {gpu_p95:.1f} %)."
        )

    if carga_grafica:
        razones.append(
            f"Existe carga gráfica relevante (media GPU {gpu_avg:.1f} %, "
            f"P95 {gpu_p95:.1f} %)."
        )

    if senal_interactiva:
        razones.append(
            "Existen señales de presentación gráfica compatibles con una "
            "carga interactiva."
        )

    if cpu_sostenida and gpu_sostenida:
        perfil = "CPU_GPU"
        confianza = "alta"
        explicacion_confianza = (
            "La CPU y la GPU muestran simultáneamente una carga sostenida, "
            "lo que permite clasificar el perfil con alta confianza."
        )
    elif cpu_sostenida:
        perfil = "CPU_SOSTENIDA"
        confianza = "alta"
        explicacion_confianza = (
            "La CPU muestra una carga sostenida y la señal disponible permite "
            "distinguir este patrón con alta confianza."
        )
    elif gpu_sostenida:
        perfil = "GPU_SOSTENIDA"
        confianza = "alta"
        explicacion_confianza = (
            "La GPU muestra una carga sostenida y la señal disponible permite "
            "distinguir este patrón con alta confianza."
        )
    elif senal_interactiva and carga_grafica:
        perfil = "INTERACTIVA_GRAFICA"
        confianza = "alta"
        explicacion_confianza = (
            "Existen simultáneamente señales de presentación (FPS y Frame Time) "
            "y una carga gráfica relevante. Estas señales son suficientes para "
            "clasificar la carga como interactiva gráfica con alta confianza; "
            "esta clasificación no implica determinar qué componente limita "
            "el rendimiento."
        )
    elif cpu_sostenida or gpu_sostenida or carga_grafica:
        perfil = "CARGA_MIXTA"
        confianza = "media"
        explicacion_confianza = (
            "Existen señales de carga relevantes, pero no presentan un patrón "
            "suficientemente definido para clasificar la carga como CPU, GPU o "
            "interactiva con alta confianza."
        )
    else:
        perfil = "INDETERMINADA"
        confianza = "baja"
        explicacion_confianza = (
            "Las señales disponibles son insuficientes para identificar con "
            "fiabilidad un patrón de carga determinado."
        )

    # Aplicabilidad: describe qué métricas pueden utilizarse para el análisis.
    # No significa que exista un problema en ellas.
    if perfil == "CPU_SOSTENIDA":
        metricas_aplicables = {
            "fps": False,
            "frametime": False,
            "cpu": True,
            "gpu": True,
            "temperaturas": True,
            "potencia": True,
            "ram": True,
            "vram": True,
            "almacenamiento": True,
        }
    elif perfil == "GPU_SOSTENIDA":
        metricas_aplicables = {
            "fps": False,
            "frametime": False,
            "cpu": True,
            "gpu": True,
            "temperaturas": True,
            "potencia": True,
            "ram": True,
            "vram": True,
            "almacenamiento": True,
        }
    elif perfil == "CPU_GPU":
        metricas_aplicables = {
            "fps": False,
            "frametime": False,
            "cpu": True,
            "gpu": True,
            "temperaturas": True,
            "potencia": True,
            "ram": True,
            "vram": True,
            "almacenamiento": True,
        }
    elif perfil == "INTERACTIVA_GRAFICA":
        metricas_aplicables = {
            "fps": True,
            "frametime": True,
            "cpu": True,
            "gpu": True,
            "temperaturas": True,
            "potencia": True,
            "ram": True,
            "vram": True,
            "almacenamiento": True,
        }
    elif perfil == "CARGA_MIXTA":
        metricas_aplicables = {
            "fps": senal_interactiva,
            "frametime": senal_interactiva,
            "cpu": True,
            "gpu": True,
            "temperaturas": True,
            "potencia": True,
            "ram": True,
            "vram": True,
            "almacenamiento": True,
        }
    else:
        metricas_aplicables = {
            "fps": False,
            "frametime": False,
            "cpu": cpu_data,
            "gpu": gpu_data,
            "temperaturas": True,
            "potencia": True,
            "ram": _present(data, "ram_used"),
            "vram": _present(data, "vram_used"),
            "almacenamiento": _present(data, "ssd_temp"),
        }

    return {
        "perfil": perfil,
        "confianza": confianza,
        "explicacion_confianza": explicacion_confianza,
        "caracteristicas": {
            "cpu_sostenida": bool(cpu_sostenida),
            "gpu_sostenida": bool(gpu_sostenida),
            "carga_grafica": bool(carga_grafica),
            "carga_interactiva": bool(senal_interactiva),
        },
        "metricas_aplicables": metricas_aplicables,
        "razones": razones,
    }


def determinar_workload(data: dict, stats: dict) -> dict[str, Any]:
    """Alias explícito y estable para el punto de entrada del módulo."""
    return determinar_perfil_carga(data, stats)
