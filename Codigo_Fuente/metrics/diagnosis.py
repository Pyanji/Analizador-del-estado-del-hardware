"""
Diagnóstico.

Responsabilidad:
    Interpretar conjuntamente las hipótesis evaluadas.

No realiza:
    - carga de telemetría
    - cálculo estadístico
    - determinación del workload
    - extracción de evidencias
    - generación de hipótesis
    - evaluación de hipótesis
    - generación de recomendaciones
    - priorización

El diagnóstico no vuelve a aplicar umbrales sobre las estadísticas.
Trabaja exclusivamente sobre las hipótesis ya evaluadas.
"""


ESTADOS_VALIDOS = {    
    "RESPALDADA",
    "PARCIALMENTE_RESPALDADA",
    "CONTRADICHA",
    "NO_EVALUABLE",
    "INSUFICIENTEMENTE_SUSTENTADA",
}

def _naturaleza_regla(resultado):
    """Obtiene la clasificación declarada por el catálogo de reglas."""
    reglas = resultado.get("reglas_aplicadas", [])
    if not isinstance(reglas, list):
        return None
    naturalezas = {
        regla.get("naturaleza")
        for regla in reglas
        if isinstance(regla, dict)
        and regla.get("naturaleza") in {"OBSERVACIONAL", "DIAGNOSTICA"}
    }
    if len(naturalezas) == 1:
        return naturalezas.pop()
    return None


def _contar_estados(evaluacion):
    """
    Cuenta las hipótesis evaluadas por estado.
    """

    conteo = {
        "RESPALDADA": 0,
        "PARCIALMENTE_RESPALDADA": 0,
        "CONTRADICHA": 0,
        "NO_EVALUABLE": 0,
        "INSUFICIENTEMENTE_SUSTENTADA": 0,
    }

    for resultado in evaluacion.values():

        estado = resultado.get("estado")

        if estado in conteo:
            conteo[estado] += 1

    return conteo


def _obtener_hipotesis_por_estado(evaluacion, estado):
    """
    Devuelve los nombres de las hipótesis que presentan un estado concreto.
    """

    return [
        nombre
        for nombre, resultado in evaluacion.items()
        if resultado.get("estado") == estado
    ]


def _interpretar_evaluacion(evaluacion):
    """
    Interpreta conjuntamente el resultado de la evaluación.

    Esta función no vuelve a evaluar las hipótesis.
    """

    conteo = _contar_estados(evaluacion)

    respaldadas = _obtener_hipotesis_por_estado(
        evaluacion,
        "RESPALDADA"
    )

    parcialmente_respaldadas = _obtener_hipotesis_por_estado(
        evaluacion,
        "PARCIALMENTE_RESPALDADA"
    )

    contradichas = _obtener_hipotesis_por_estado(
        evaluacion,
        "CONTRADICHA"
    )

    no_evaluables = _obtener_hipotesis_por_estado(
        evaluacion,
        "NO_EVALUABLE"
    )

    insuficientemente_sustentadas = _obtener_hipotesis_por_estado(
        evaluacion,
        "INSUFICIENTEMENTE_SUSTENTADA"
    )
    
    observacionales_respaldadas = [
        nombre
        for nombre, resultado in evaluacion.items()
        if (
            resultado.get("estado") == "RESPALDADA"
            and _naturaleza_regla(resultado) == "OBSERVACIONAL"
        )
    ]

    diagnosticas_respaldadas = [
        nombre
        for nombre in respaldadas
        if _naturaleza_regla(evaluacion[nombre]) == "DIAGNOSTICA"
    ]

    return {
        "hipotesis_respaldadas": respaldadas,
        "hipotesis_observacionales_respaldadas": (
            observacionales_respaldadas
        ),
        "hipotesis_diagnosticas_respaldadas": diagnosticas_respaldadas,
        "hipotesis_parcialmente_respaldadas": parcialmente_respaldadas,
        "hipotesis_contradichas": contradichas,
        "hipotesis_no_evaluables": no_evaluables,
        "hipotesis_insuficientemente_sustentadas": (
            insuficientemente_sustentadas
        ),
        "conteo_estados": conteo,
    }

def _determinar_estado_global(interpretacion):
    """
    Determina el estado global del diagnóstico a partir de los
    estados ya establecidos por la evaluación.

    No aplica nuevos umbrales técnicos.
    """

    observacionales = interpretacion[
        "hipotesis_observacionales_respaldadas"
    ]
    diagnosticas = interpretacion[
        "hipotesis_diagnosticas_respaldadas"
    ]

    if observacionales and not diagnosticas:
        return "OBSERVACION_RESPALDADA"
        
    if interpretacion["hipotesis_respaldadas"]:
        if (
            interpretacion["hipotesis_parcialmente_respaldadas"]
            or interpretacion["hipotesis_insuficientemente_sustentadas"]
        ):
            return "DIAGNOSTICO_CON_HIPOTESIS_RESPALDADAS"

        return "DIAGNOSTICO_RESPALDADO"

    if interpretacion["hipotesis_parcialmente_respaldadas"]:
        return "DIAGNOSTICO_PARCIAL"

    if interpretacion["hipotesis_contradichas"]:
        if (
            interpretacion["hipotesis_insuficientemente_sustentadas"]
            or interpretacion["hipotesis_no_evaluables"]
        ):
            return "DIAGNOSTICO_NO_CONCLUYENTE"

        return "HIPOTESIS_CONTRADICHAS"

    if interpretacion["hipotesis_insuficientemente_sustentadas"]:
        return "DIAGNOSTICO_NO_CONCLUYENTE"

    if interpretacion["hipotesis_no_evaluables"]:
        return "DIAGNOSTICO_NO_EVALUABLE"

    return "SIN_DIAGNOSTICO"


def _generar_resumen(interpretacion, estado_global):
    """
    Genera un resumen textual basado únicamente en la evaluación.
    """

    respaldadas = interpretacion["hipotesis_respaldadas"]
    parcialmente = interpretacion[
        "hipotesis_parcialmente_respaldadas"
    ]
    contradichas = interpretacion["hipotesis_contradichas"]
    insuficientes = interpretacion[
        "hipotesis_insuficientemente_sustentadas"
    ]
    no_evaluables = interpretacion["hipotesis_no_evaluables"]

    resumen = []

    diagnosticas_respaldadas = interpretacion[
        "hipotesis_diagnosticas_respaldadas"
    ]
    observacionales_respaldadas = interpretacion[
        "hipotesis_observacionales_respaldadas"
    ]

    if diagnosticas_respaldadas:
        resumen.append(
            "Existen hipótesis diagnósticas con respaldo suficiente "
            "según la evaluación realizada."
        )

    if observacionales_respaldadas:
        resumen.append(
            "La evidencia respalda una o más observaciones de telemetría; "
            "por sí solas no establecen un diagnóstico ni causalidad."
        )
    if parcialmente:
        resumen.append(
            "Existen hipótesis con respaldo parcial que "
            "requieren interpretación conjunta."
        )

    if contradichas:
        resumen.append(
            "Existen hipótesis contradichas por las evidencias "
            "consideradas en la evaluación."
        )

    if insuficientes:
        resumen.append(
            "Existen hipótesis para las que la evidencia disponible "
            "no permite establecer un respaldo suficiente."
        )

    if no_evaluables:
        resumen.append(
            "Existen hipótesis que no han podido ser evaluadas."
        )

    if not resumen:
        resumen.append(
            "No existen elementos suficientes para establecer "
            "un diagnóstico."
        )

    return {
        "estado": estado_global,
        "resumen": resumen,
        "conclusion": " ".join(resumen),
    }


def generar_diagnostico(evaluacion, reglas_no_evaluables_cobertura=None):
    """
    Genera el diagnóstico a partir de las hipótesis evaluadas.

    Parámetros:
        evaluacion:
            Resultado de evaluar_hipotesis().

    Devuelve:
        Estructura de diagnóstico basada exclusivamente en la
        evaluación recibida.
    """

    if not isinstance(evaluacion, dict):
        raise TypeError(
            "La evaluación debe ser un diccionario de hipótesis evaluadas."
        )

    interpretacion = _interpretar_evaluacion(evaluacion)

    estado_global = _determinar_estado_global(
        interpretacion
    )

    resumen = _generar_resumen(
        interpretacion,
        estado_global
    )

    return {
        "estado": estado_global,
        "resumen": resumen["resumen"],
        "conclusion": resumen["conclusion"],
        "hipotesis_evaluadas": evaluacion,
        "interpretacion": interpretacion,
        "reglas_no_evaluables_cobertura": (
            reglas_no_evaluables_cobertura
            if isinstance(reglas_no_evaluables_cobertura, list)
            else []
        ),
    }
