"""
Sistema de recomendaciones.

Genera recomendaciones a partir de hipótesis respaldadas en el diagnóstico.
No carga telemetría ni vuelve a evaluar hipótesis.
La priorización pertenece a una fase posterior.
"""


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


def _recomendaciones_fps(diagnostico):
    return []


def _recomendaciones_frametime(diagnostico):
    return []


def _recomendaciones_gpu(diagnostico):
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
            "texto": (
                "Comprueba que los ventiladores de la GPU giren y que sus "
                "rejillas de ventilación no estén obstruidas. Repite la prueba "
                "y comprueba si vuelve a alcanzar temperaturas límite."
            ),
        }
    ]


def _recomendaciones_cpu(diagnostico):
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
    texto = (
        "Comprueba que el ventilador del procesador funcione y que el "
        "disipador y las rejillas no estén obstruidos. Repite la prueba "
        "y comprueba si vuelve a alcanzar temperaturas límite."
    )
    if coinciden_tjunction_prochot:
        texto += (
            " También se registró una señal de protección del procesador."
        )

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


def _recomendaciones_ram(diagnostico):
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
            "texto": (
                "Cierra programas que no necesites y repite una sesión "
                "comparable. Comprueba si aumenta la memoria RAM disponible "
                "y si disminuyen los tirones."
            ),
        }
    ]


def _recomendaciones_vram(diagnostico):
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
                "texto": (
                    "Si notas tirones, prueba bajar un nivel la calidad de "
                    "las texturas y repite una sesión comparable. Compara los "
                    "tirones y el uso de VRAM; el pico observado no demuestra "
                "que ambos estén relacionados. Si continúan, prueba bajar "
                "un nivel las sombras o la distancia de dibujado, cambiando "
                "una sola opción cada vez."
                ),
            }
        ]

    return [
        {
            "id": "REC-VRAM-001",
            "activada_por": {
                "id_regla": "R-0001",
                "tipo_hipotesis": "PRESION_CAPACIDAD_VRAM",
            },
            "texto": (
                "Reduce un nivel la calidad de las texturas y repite una "
                "sesión comparable. Compara si bajan el uso de VRAM y los "
                "tirones; este cambio ayuda a comprobar una posible relación, "
                "pero no prueba por sí solo la causa. Si persisten, prueba "
                "bajar un nivel las sombras o la distancia de dibujado, una "
                "opción cada vez."
            ),
        }
    ]


def _recomendaciones_sistema(diagnostico):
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
            "texto": (
                "Revisa en el Administrador de tareas qué procesos elevan "
                "la memoria comprometida y compara la RAM física disponible "
                "en el punto de mayor compromiso. Si ambas señales se "
                "mantienen reducidas, registra fallos de página duros por "
                "segundo y correlaciónalos en el tiempo. Un pico de compromiso "
                "no demuestra por sí solo paginación activa ni presión física; "
                "no ajustes el archivo de paginación solo por su porcentaje."
            ),
        }
    ]


def generar_recomendaciones(diagnostico):
    """
    Genera recomendaciones para las hipótesis respaldadas que tengan
    una regla de recomendación implementada.
    """
    if not isinstance(diagnostico, dict):
        raise TypeError("El diagnóstico debe ser un diccionario.")

    return {
        "fps": _recomendaciones_fps(diagnostico),
        "frametime": _recomendaciones_frametime(diagnostico),
        "gpu": _recomendaciones_gpu(diagnostico),
        "cpu": _recomendaciones_cpu(diagnostico),
        "ram": _recomendaciones_ram(diagnostico),
        "vram": _recomendaciones_vram(diagnostico),
        "sistema": _recomendaciones_sistema(diagnostico),
    }
