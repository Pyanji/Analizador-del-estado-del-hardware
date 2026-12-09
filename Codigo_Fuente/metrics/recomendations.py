"""
Sistema de recomendaciones.

Genera recomendaciones a partir de hipótesis respaldadas en el diagnóstico.
No carga telemetría ni vuelve a evaluar hipótesis.
La priorización pertenece a una fase posterior.
"""

from localization import DEFAULT_LANGUAGE, tr


def _hipotesis_respaldada(diagnostico, tipo_hipotesis, id_regla=None):
    hipotesis_evaluadas = diagnostico.get("hipotesis_evaluadas", {})
    if not isinstance(hipotesis_evaluadas, dict):
        return False

    for resultado in hipotesis_evaluadas.values():
        if not isinstance(resultado, dict):
            continue

        hipotesis = resultado.get("hipotesis", {})
        if not isinstance(hipotesis, dict):
            continue

        if (
            hipotesis.get("tipo") == tipo_hipotesis
            and resultado.get("estado") == "RESPALDADA"
            and (
                id_regla is None
                or hipotesis.get("id_regla") == id_regla
            )
        ):
            return True

    return False


def _hipotesis_diagnostica_respaldada(
    diagnostico,
    tipo_hipotesis,
    id_regla=None,
):
    """Solo activa acciones correctivas para hipótesis diagnósticas."""
    interpretacion = diagnostico.get("interpretacion", {})
    if not isinstance(interpretacion, dict):
        return False
    diagnosticas = interpretacion.get(
        "hipotesis_diagnosticas_respaldadas",
        [],
    )
    if not isinstance(diagnosticas, list):
        return False

    evaluadas = diagnostico.get("hipotesis_evaluadas", {})
    if not isinstance(evaluadas, dict):
        return False

    for hypothesis_id in diagnosticas:
        resultado = evaluadas.get(hypothesis_id, {})
        hypothesis = resultado.get("hipotesis", {})
        if not isinstance(hypothesis, dict):
            continue
        if (
            resultado.get("estado") == "RESPALDADA"
            and hypothesis.get("tipo") == tipo_hipotesis
            and (
                id_regla is None
                or hypothesis.get("id_regla") == id_regla
            )
        ):
            return True
    return False


def _recomendaciones_fps(diagnostico, language=DEFAULT_LANGUAGE):
    return []


def _recomendaciones_frametime(diagnostico, language=DEFAULT_LANGUAGE):
    return []


def _recomendaciones_gpu(diagnostico, language=DEFAULT_LANGUAGE):
    if not _hipotesis_respaldada(
        diagnostico,
        "LIMITE_TERMICO_GPU_ALCANZADO",
        id_regla="R-0003",
    ):
        return []

    return [
        {
            "id": "REC-GPU-001",
            "activada_por": {
                "id_regla": "R-0003",
                "tipo_hipotesis": "LIMITE_TERMICO_GPU_ALCANZADO",
            },
            "texto": tr("rec.REC-GPU-001", language),
        }
    ]


def _recomendaciones_cpu(diagnostico, language=DEFAULT_LANGUAGE):
    if not _hipotesis_respaldada(
        diagnostico,
        "LIMITE_TERMICO_CPU_ALCANZADO",
        id_regla="R-0005",
    ):
        return []

    coinciden_tjunction_prochot = _hipotesis_respaldada(
        diagnostico,
        "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS",
        id_regla="R-0012",
    )
    texto = tr("rec.REC-CPU-001", language)
    if coinciden_tjunction_prochot:
        texto += tr("rec.REC-CPU-001.prochot_suffix", language)

    return [
        {
            "id": "REC-CPU-001",
            "activada_por": {
                "id_regla": "R-0005",
                "tipo_hipotesis": "LIMITE_TERMICO_CPU_ALCANZADO",
            },
            "texto": texto,
        }
    ]


def _recomendaciones_ram(diagnostico, language=DEFAULT_LANGUAGE):
    if not _hipotesis_respaldada(
        diagnostico,
        "PRESION_FISICA_RAM_SOSTENIDA_OBSERVADA",
    ):
        return []

    return [
        {
            "id": "REC-RAM-001",
            "activada_por": {
                "tipo_hipotesis": "PRESION_FISICA_RAM_SOSTENIDA_OBSERVADA",
            },
            "texto": tr("rec.REC-RAM-001", language),
        }
    ]


def _recomendaciones_vram(diagnostico, language=DEFAULT_LANGUAGE):
    pressure = _hipotesis_respaldada(
        diagnostico,
        "PRESION_CAPACIDAD_VRAM",
    )
    peak = _hipotesis_respaldada(
        diagnostico,
        "PICO_VRAM_CERCANO_CAPACIDAD_OBSERVADO",
        id_regla="R-0010",
    )
    if not pressure and not peak:
        return []

    if peak and not pressure:
        return [
            {
                "id": "REC-VRAM-002",
                "activada_por": {
                    "id_regla": "R-0010",
                    "tipo_hipotesis": "PICO_VRAM_CERCANO_CAPACIDAD_OBSERVADO",
                },
                "texto": tr("rec.REC-VRAM-002", language),
            }
        ]

    return [
        {
            "id": "REC-VRAM-001",
            "activada_por": {
                "id_regla": "R-0001",
                "tipo_hipotesis": "PRESION_CAPACIDAD_VRAM",
            },
            "texto": tr("rec.REC-VRAM-001", language),
        }
    ]


def _recomendaciones_sistema(diagnostico, language=DEFAULT_LANGUAGE):
    if not _hipotesis_respaldada(
        diagnostico,
        "MARGEN_COMPROMISO_MEMORIA_BAJO_OBSERVADO",
        id_regla="R-0008",
    ):
        return []

    return [
        {
            "id": "REC-SYSTEM-001",
            "activada_por": {
                "id_regla": "R-0008",
                "tipo_hipotesis": "MARGEN_COMPROMISO_MEMORIA_BAJO_OBSERVADO",
            },
            "texto": tr("rec.REC-SYSTEM-001", language),
        }
    ]


def generar_recomendaciones(diagnostico, language=DEFAULT_LANGUAGE):
    """
    Genera recomendaciones para las hipótesis respaldadas que tengan
    una regla de recomendación implementada.
    """
    if not isinstance(diagnostico, dict):
        raise TypeError("El diagnóstico debe ser un diccionario.")

    return {
        "fps": _recomendaciones_fps(diagnostico, language),
        "frametime": _recomendaciones_frametime(diagnostico, language),
        "gpu": _recomendaciones_gpu(diagnostico, language),
        "cpu": _recomendaciones_cpu(diagnostico, language),
        "ram": _recomendaciones_ram(diagnostico, language),
        "vram": _recomendaciones_vram(diagnostico, language),
        "sistema": _recomendaciones_sistema(diagnostico, language),
    }