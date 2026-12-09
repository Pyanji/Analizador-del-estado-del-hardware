"""Evaluación de hipótesis conforme a SPEC-0006.

Consume hipótesis ya formuladas y comprueba exclusivamente la disponibilidad,
coherencia y suficiencia de las evidencias que cada hipótesis declara.
No formula hipótesis, no resuelve parámetros y no introduce umbrales nuevos.
"""
from __future__ import annotations
import math
from copy import deepcopy

from metrics.rule_catalog import MARGEN_CRITICO_MEMORIA_MB, REGLAS_EVALUACION

ESTADOS_VALIDOS = {
    "RESPALDADA",
    "PARCIALMENTE_RESPALDADA",
    "CONTRADICHA",
    "NO_EVALUABLE",
    "INSUFICIENTEMENTE_SUSTENTADA",
}

# Las reglas actuales que dependen de un extremo, percentil o recuento de una
# serie solo se evalúan cuando esa serie cubre todas las muestras del periodo.
# Es una política de completitud, no un porcentaje mínimo arbitrario. Se
# mantiene por modo para poder definir excepciones por tipo de métrica cuando
# haya capturas suficientes para calibrarlas.
MODOS_REQUIEREN_SERIE_COMPLETA = {
    "capacidad",
    "limite_termico_gpu",
    "limite_termico_cpu",
    "ocupacion_p95",
    "observacion_umbral",
}

MARGEN_CRITICO_MB = MARGEN_CRITICO_MEMORIA_MB


def _buscar_evidencia(evidencias, evidencia_id):
    if not isinstance(evidencias, dict):
        return None
    for evidencia in evidencias.values():
        if isinstance(evidencia, dict) and evidencia.get("id") == evidencia_id:
            return evidencia
    return None


def _valor_evidencia(evidencia):
    if not isinstance(evidencia, dict):
        return None
    contenido = evidencia.get("contenido")
    if not isinstance(contenido, dict):
        return None
    for clave in ("valor", "value", "max", "capacidad", "used_max"):
        valor = contenido.get(clave)
        if (
            isinstance(valor, (int, float))
            and not isinstance(valor, bool)
            and math.isfinite(valor)
        ):
            return valor
    return None


def _numero_evaluable(valor):
    return (
        isinstance(valor, (int, float))
        and not isinstance(valor, bool)
        and math.isfinite(valor)
    )


def _problema_cobertura(regla, evidencias):
    """Devuelve un motivo si una serie estadística no cubre todo el periodo."""
    if regla.get("modo_evaluacion") not in MODOS_REQUIEREN_SERIE_COMPLETA:
        return None, []

    declaradas = regla.get("evidencias_requeridas", [])
    requeridas = []
    for evidencia_id in declaradas:
        if isinstance(evidencia_id, list):
            requeridas.extend(evidencia_id)
        else:
            requeridas.append(evidencia_id)

    revisadas = []
    for evidencia_id in requeridas:
        evidencia = _buscar_evidencia(evidencias, evidencia_id)
        if evidencia is None:
            continue

        origenes = evidencia.get("origen", [])
        if isinstance(origenes, str):
            origenes = [origenes]
        elif not isinstance(origenes, (list, tuple)):
            origenes = []
        es_serie_estadistica = any(
            isinstance(origen, str) and origen.startswith("statistics.")
            for origen in origenes
        )
        if not es_serie_estadistica:
            continue

        contexto = evidencia.get("contexto", {})
        if not isinstance(contexto, dict):
            contexto = {}
        validas = contexto.get(
            "muestras_validas",
            contexto.get("valid_samples"),
        )
        totales = contexto.get(
            "muestras_totales",
            contexto.get("total_samples"),
        )
        if (
            not _numero_evaluable(validas)
            or not _numero_evaluable(totales)
            or totales <= 0
            or validas < 0
            or validas > totales
        ):
            revisadas.append({
                "evidencia": evidencia_id,
                "serie_completa": False,
                "motivo": "No hay recuentos de cobertura válidos.",
            })
            return (
                f"No se puede comprobar la cobertura de {evidencia_id}; "
                "faltan recuentos válidos y totales de la serie.",
                revisadas,
            )

        revisadas.append({
            "evidencia": evidencia_id,
            "muestras_validas": int(validas),
            "muestras_totales": int(totales),
            "serie_completa": validas == totales,
        })
        if validas != totales:
            return (
                f"La evidencia {evidencia_id} solo cubre {int(validas)} de "
                f"{int(totales)} muestras del periodo; la regla requiere la "
                "serie completa para respaldar o contradecir el criterio.",
                revisadas,
            )

    return None, revisadas


def detectar_reglas_no_evaluables_por_cobertura(evidencias, hipotesis=None):
    """Lista reglas aplicables con evidencia estadística incompleta.

    No formula hipótesis ni evalúa sus umbrales. Una regla con alternativas
    se considera cubierta si al menos una ruta completa tiene cobertura total.
    """
    salida = []
    tipos_ya_formulados = {
        item.get("tipo")
        for item in (hipotesis or {}).values()
        if isinstance(item, dict)
    }

    for regla in REGLAS_EVALUACION.values():
        if regla.get("modo_evaluacion") not in MODOS_REQUIEREN_SERIE_COMPLETA:
            continue
        if regla.get("tipo_hipotesis") in tipos_ya_formulados:
            continue

        declaradas = regla.get("evidencias_requeridas", [])
        if declaradas and all(isinstance(item, str) for item in declaradas):
            rutas = [declaradas]
        else:
            rutas = [
                item if isinstance(item, list) else [item]
                for item in declaradas
            ]

        rutas_incompletas = []
        ruta_completa = False

        for ruta in rutas:
            evidencias_ruta = []
            ruta_disponible = True
            for evidencia_id in ruta:
                evidencia = _buscar_evidencia(evidencias, evidencia_id)
                if evidencia is None:
                    ruta_disponible = False
                    break
                origenes = evidencia.get("origen", [])
                if isinstance(origenes, str):
                    origenes = [origenes]
                if any(
                    isinstance(origen, str)
                    and origen.startswith("statistics.")
                    for origen in origenes
                ):
                    evidencias_ruta.append((evidencia_id, evidencia))

            if not ruta_disponible or not evidencias_ruta:
                continue

            detalles = []
            ruta_completa_actual = True
            for evidencia_id, evidencia in evidencias_ruta:
                contexto = evidencia.get("contexto", {})
                if not isinstance(contexto, dict):
                    contexto = {}
                validas = contexto.get(
                    "muestras_validas", contexto.get("valid_samples")
                )
                totales = contexto.get(
                    "muestras_totales", contexto.get("total_samples")
                )
                if (
                    not _numero_evaluable(validas)
                    or not _numero_evaluable(totales)
                    or totales <= 0
                    or validas < 0
                    or validas > totales
                ):
                    ruta_completa_actual = False
                    detalles.append({
                        "evidencia": evidencia_id,
                        "motivo": "No hay recuentos de cobertura válidos.",
                    })
                elif validas != totales:
                    ruta_completa_actual = False
                    detalles.append({
                        "evidencia": evidencia_id,
                        "muestras_validas": int(validas),
                        "muestras_totales": int(totales),
                        "cobertura_pct": 100.0 * validas / totales,
                    })

            if ruta_completa_actual:
                ruta_completa = True
                break
            if detalles:
                rutas_incompletas.append(detalles)

        if rutas_incompletas and not ruta_completa:
            salida.append({
                "id_regla": regla.get("id_regla"),
                "tipo_hipotesis": regla.get("tipo_hipotesis"),
                "rutas_incompletas": rutas_incompletas,
                "advertencia": (
                    "La cobertura porcentual no indica cómo se distribuyen "
                    "temporalmente las muestras válidas."
                ),
            })

    return salida


def _regla_para(hipotesis):
    if not isinstance(hipotesis, dict):
        return None
    rid = hipotesis.get("id_regla")
    if rid in REGLAS_EVALUACION:
        return REGLAS_EVALUACION[rid]
    contexto = hipotesis.get("contexto_formulacion")
    if isinstance(contexto, dict):
        regla = contexto.get("regla")
        if isinstance(regla, dict) and regla.get("id_regla") in REGLAS_EVALUACION:
            return REGLAS_EVALUACION[regla["id_regla"]]
    return None


def _evaluar_capacidad(hipotesis, evidencias, regla):
    ids = hipotesis.get("evidencias_origen", [])
    if not isinstance(ids, list) or not ids:
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": "La Hipótesis no declara Evidencias de origen.",
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    disponibles = []
    for eid in ids:
        ev = _buscar_evidencia(evidencias, eid)
        if ev is not None:
            disponibles.append(ev)

    if len(disponibles) != len(ids):
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": "No están disponibles todas las Evidencias declaradas por la Hipótesis.",
            "evidencias_utilizadas": [e.get("id") for e in disponibles],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    por_id = {e.get("id"): e for e in disponibles}
    req = regla["evidencias_requeridas"]
    if any(eid not in por_id for eid in req):
        return {
            "estado": "INSUFICIENTEMENTE_SUSTENTADA",
            "justificacion": "La Hipótesis no contiene todas las Evidencias requeridas por su regla de evaluación.",
            "evidencias_utilizadas": [e.get("id") for e in disponibles],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    usados = [por_id[eid] for eid in req]
    valores = [_valor_evidencia(e) for e in usados]
    if any(v is None for v in valores):
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": "Una o más Evidencias requeridas no contienen un valor numérico evaluable.",
            "evidencias_utilizadas": req,
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    utilizada, capacidad = valores[0], valores[1]
    margen = regla["umbral"]
    metrica = regla.get("metrica", "la utilización observada")
    unidad = regla.get("unidad", "")
    if utilizada >= (capacidad - margen):
        estado = "RESPALDADA"
        justificacion = (
            f"{metrica.capitalize()} ({utilizada:g} {unidad}) alcanza, "
            "supera o se aproxima críticamente a la capacidad resuelta "
            f"({capacidad:g} {unidad})."
        )
    else:
        estado = "CONTRADICHA"
        justificacion = (
            f"{metrica.capitalize()} ({utilizada:g} {unidad}) queda por "
            "debajo del criterio de proximidad a la capacidad resuelta "
            f"({capacidad:g} {unidad})."
        )

    return {
        "estado": estado,
        "justificacion": justificacion,
        "evidencias_utilizadas": req,
        "funcion_evidencias": {
            req[0]: metrica.capitalize(),
            req[1]: "Capacidad de referencia resuelta.",
        },
        "reglas_aplicadas": [dict(regla)],
        "parametros_utilizados": {},
        "valores_evaluacion": {
            regla.get("clave_valor", "utilizacion_observada"): utilizada,
            "capacidad_resuelta": capacidad,
        },
    }


def _evaluar_limite_termico_gpu(hipotesis, evidencias, regla):
    ids = hipotesis.get("evidencias_origen", [])
    if not isinstance(ids, list) or not ids:
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": "La hipótesis no declara evidencias de origen.",
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    por_id = {}
    for evidencia_id in ids:
        evidencia = _buscar_evidencia(evidencias, evidencia_id)
        if evidencia is None:
            return {
                "estado": "NO_EVALUABLE",
                "justificacion": (
                    f"No está disponible la evidencia {evidencia_id}."
                ),
                "evidencias_utilizadas": list(por_id),
                "reglas_aplicadas": [dict(regla)],
                "parametros_utilizados": {},
            }
        por_id[evidencia_id] = evidencia

    pares = (
        ("E-GPU-EDGE-TEMP-MAX", "E-GPU-EDGE-LIMIT", "Edge"),
        (
            "E-GPU-HOTSPOT-TEMP-MAX",
            "E-GPU-HOTSPOT-LIMIT",
            "Hotspot",
        ),
    )
    comparaciones = []
    for temperatura_id, limite_id, etiqueta in pares:
        if temperatura_id not in por_id or limite_id not in por_id:
            continue

        temperatura = _valor_evidencia(por_id[temperatura_id])
        limite = _valor_evidencia(por_id[limite_id])
        if temperatura is None or limite is None:
            continue
        comparaciones.append((temperatura_id, limite_id, etiqueta, temperatura, limite))

    if not comparaciones:
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": (
                "No hay un par válido de temperatura y límite térmico GPU."
            ),
            "evidencias_utilizadas": list(por_id),
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    alcanzados = [
        comparacion
        for comparacion in comparaciones
        if comparacion[3] >= comparacion[4]
    ]
    ids_utilizados = [
        evidencia_id
        for comparacion in comparaciones
        for evidencia_id in comparacion[:2]
    ]

    if alcanzados:
        detalle = "; ".join(
            f"{etiqueta}: {temperatura:g} °C >= {limite:g} °C"
            for _, _, etiqueta, temperatura, limite in alcanzados
        )
        estado = "RESPALDADA"
        justificacion = f"Se alcanzó al menos un límite térmico GPU ({detalle})."
    else:
        detalle = "; ".join(
            f"{etiqueta}: {temperatura:g} °C < {limite:g} °C"
            for _, _, etiqueta, temperatura, limite in comparaciones
        )
        estado = "CONTRADICHA"
        justificacion = f"Los límites térmicos GPU evaluables no se alcanzaron ({detalle})."

    return {
        "estado": estado,
        "justificacion": justificacion,
        "evidencias_utilizadas": ids_utilizados,
        "reglas_aplicadas": [dict(regla)],
        "parametros_utilizados": {},
        "valores_evaluacion": {
            etiqueta: {
                "temperatura_maxima": temperatura,
                "limite_resuelto": limite,
            }
            for _, _, etiqueta, temperatura, limite in comparaciones
        },
    }


def _evaluar_generica(hipotesis, evidencias):
    ids = hipotesis.get("evidencias_origen", []) if isinstance(hipotesis, dict) else []
    if not ids:
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": "La Hipótesis no declara Evidencias de origen.",
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [],
            "parametros_utilizados": {},
        }
    disponibles = [eid for eid in ids if _buscar_evidencia(evidencias, eid) is not None]
    if not disponibles:
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": "Las Evidencias declaradas por la Hipótesis no están disponibles.",
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [],
            "parametros_utilizados": {},
        }
    return {
        "estado": "INSUFICIENTEMENTE_SUSTENTADA",
        "justificacion": "La Hipótesis dispone de Evidencias, pero no existe una regla de evaluación específica implementada para su tipo.",
        "evidencias_utilizadas": disponibles,
        "reglas_aplicadas": [],
        "parametros_utilizados": {},
    }


def _evaluar_ocupacion_p95(hipotesis, evidencias, regla):
    """Evalúa una observación de alta ocupación sin inferir causalidad."""
    evidencia_id = regla["evidencias_requeridas"][0]
    declaradas = (
        hipotesis.get("evidencias_origen", [])
        if isinstance(hipotesis, dict)
        else []
    )
    if not isinstance(declaradas, list) or evidencia_id not in declaradas:
        return {
            "estado": "INSUFICIENTEMENTE_SUSTENTADA",
            "justificacion": (
                "La hipótesis no declara la evidencia de ocupación que exige "
                "su regla."
            ),
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    evidencia = _buscar_evidencia(evidencias, evidencia_id)
    valor = _valor_evidencia(evidencia)
    sujeto = regla["sujeto"]
    etiqueta = "CPU" if sujeto == "CPU" else "GPU"

    if valor is None:
        estado = "NO_EVALUABLE"
        justificacion = (
            f"La evidencia {evidencia_id} no está disponible o no contiene "
            "un valor numérico válido."
        )
        utilizadas = []
    else:
        threshold = regla["umbral"]
        estado = "RESPALDADA" if valor >= threshold else "CONTRADICHA"
        justificacion = (
            f"La ocupación P95 de {etiqueta} observada es {valor:g} %; "
            + (
                f"alcanza o supera el umbral operativo de {threshold:g} %."
                if valor >= threshold
                else f"queda por debajo del umbral operativo de {threshold:g} %."
            )
        )
        utilizadas = [evidencia_id]

    return {
        "estado": estado,
        "justificacion": justificacion,
        "evidencias_utilizadas": utilizadas,
        "reglas_aplicadas": [regla],
        "parametros_utilizados": {},
        "valores_evaluacion": {
            f"{sujeto.lower()}_usage_p95": valor,
            "umbral_pct": regla["umbral"],
        },
    }


def _evaluar_observacion_por_umbral(hipotesis, evidencias, regla):
    """Evalúa una señal cuantitativa observacional sin inferir causalidad."""
    evidence_id = regla["evidencias_requeridas"][0]
    declaradas = (
        hipotesis.get("evidencias_origen", [])
        if isinstance(hipotesis, dict)
        else []
    )
    if not isinstance(declaradas, list) or evidence_id not in declaradas:
        return {
            "estado": "INSUFICIENTEMENTE_SUSTENTADA",
            "justificacion": (
                "La hipótesis no declara la evidencia que exige su regla."
            ),
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    evidencia = _buscar_evidencia(evidencias, evidence_id)
    valor = _valor_evidencia(evidencia)
    threshold = regla["umbral"]
    unidad = regla["unidad"]
    metrica = regla["metrica"]

    if valor is None:
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": (
                f"La evidencia {evidence_id} no está disponible o no contiene "
                "un valor numérico válido."
            ),
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    respaldada = valor >= threshold
    comparador = ">=" if respaldada else "<"
    estado = "RESPALDADA" if respaldada else "CONTRADICHA"
    if regla["tipo_hipotesis"] == "INDICADOR_PROCHOT_CPU_OBSERVADO":
        contexto = evidencia.get("contexto", {}) if isinstance(evidencia, dict) else {}
        valid_samples = (
            contexto.get("muestras_validas")
            if isinstance(contexto, dict)
            else None
        )
        active_pct = (
            contexto.get("porcentaje_muestras_activas")
            if isinstance(contexto, dict)
            else None
        )
        if _numero_evaluable(valid_samples) and _numero_evaluable(active_pct):
            justificacion = (
                "HWiNFO registró IA: PROCHOT activo en "
                f"{valor:g} de {valid_samples:g} muestras válidas "
                f"({active_pct:.2f} %). El indicador no identifica por sí solo "
                "si la señal fue interna o externa ni su causa."
            )
        else:
            justificacion = (
                "HWiNFO registró IA: PROCHOT activo en al menos una muestra. "
                "El indicador no identifica por sí solo la causa."
            )
    else:
        justificacion = (
            f"{metrica.capitalize()} fue {valor:.2f}{unidad}; "
            f"el umbral operativo es {threshold:g}{unidad} ({comparador})."
        )
    values = {regla["clave_valor"]: valor, "umbral": threshold}

    if regla["tipo_hipotesis"] == "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS":
        contexto = evidencia.get("contexto", {}) if isinstance(evidencia, dict) else {}
        valid_samples = (
            contexto.get("muestras_validas")
            if isinstance(contexto, dict)
            else None
        )
        coincidence_pct = (
            contexto.get("porcentaje_muestras_coincidentes")
            if isinstance(contexto, dict)
            else None
        )
        if _numero_evaluable(valid_samples) and _numero_evaluable(coincidence_pct):
            justificacion = (
                "CPU alcanzó Tjunction mientras IA: PROCHOT estaba activo en "
                f"{valor:g} de {valid_samples:g} muestras válidas "
                f"({coincidence_pct:.2f} %). La coincidencia no identifica "
                "por sí sola la causa ni demuestra pérdida de rendimiento."
            )
            values["cpu_tjunction_limit_c"] = contexto.get(
                "limite_tjunction_c"
            )
            values["cpu_tjunction_prochot_valid_samples"] = valid_samples
            values["cpu_tjunction_prochot_coincident_pct"] = coincidence_pct

    if regla["tipo_hipotesis"] == "INDICADOR_PROCHOT_CPU_OBSERVADO":
        contexto = evidencia.get("contexto", {}) if isinstance(evidencia, dict) else {}
        if isinstance(contexto, dict):
            valid_samples = contexto.get("muestras_validas")
            active_pct = contexto.get("porcentaje_muestras_activas")
            if _numero_evaluable(valid_samples):
                values["cpu_prochot_valid_samples"] = valid_samples
            if _numero_evaluable(active_pct):
                values["cpu_prochot_active_pct"] = active_pct

    if regla["tipo_hipotesis"] == "MARGEN_COMPROMISO_MEMORIA_BAJO_OBSERVADO":
        contexto = evidencia.get("contexto", {}) if isinstance(evidencia, dict) else {}
        if isinstance(contexto, dict):
            available = contexto.get("available_at_peak_mb")
            if _numero_evaluable(available):
                values["available_commit_at_peak_mb"] = available
            physical_available = contexto.get(
                "physical_memory_available_at_peak_mb"
            )
            if _numero_evaluable(physical_available):
                values["physical_memory_available_at_commit_peak_mb"] = (
                    physical_available
                )

    return {
        "estado": estado,
        "justificacion": justificacion,
        "evidencias_utilizadas": [evidence_id],
        "reglas_aplicadas": [dict(regla)],
        "parametros_utilizados": {},
        "valores_evaluacion": values,
    }


def _evaluar_cpu_tjunction(hipotesis, evidencias, regla):
    """Evalúa la temperatura máxima CPU frente a su Tjunction resuelto."""
    ids = hipotesis.get("evidencias_origen", [])
    requeridas = regla["evidencias_requeridas"]

    if not isinstance(ids, list) or not all(eid in ids for eid in requeridas):
        return {
            "estado": "INSUFICIENTEMENTE_SUSTENTADA",
            "justificacion": (
                "La hipótesis no declara la temperatura máxima CPU y el "
                "límite Tjunction requeridos."
            ),
            "evidencias_utilizadas": [],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    evidencias_requeridas = {
        evidencia_id: _buscar_evidencia(evidencias, evidencia_id)
        for evidencia_id in requeridas
    }
    if any(evidencia is None for evidencia in evidencias_requeridas.values()):
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": (
                "No están disponibles todas las evidencias necesarias para "
                "evaluar el límite térmico CPU."
            ),
            "evidencias_utilizadas": [
                evidencia_id
                for evidencia_id, evidencia in evidencias_requeridas.items()
                if evidencia is not None
            ],
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    temperatura = _valor_evidencia(
        evidencias_requeridas["E-CPU-TEMP-MAX"]
    )
    limite = _valor_evidencia(
        evidencias_requeridas["E-CPU-TJUNCTION-LIMIT"]
    )
    if temperatura is None or limite is None:
        return {
            "estado": "NO_EVALUABLE",
            "justificacion": (
                "La temperatura máxima CPU o el límite Tjunction no contiene "
                "un valor numérico finito evaluable."
            ),
            "evidencias_utilizadas": requeridas,
            "reglas_aplicadas": [dict(regla)],
            "parametros_utilizados": {},
        }

    respaldada = temperatura >= limite
    estado = "RESPALDADA" if respaldada else "CONTRADICHA"
    comparador = ">=" if respaldada else "<"
    justificacion = (
        f"La temperatura máxima CPU ({temperatura:g} °C) {comparador} "
        f"el límite Tjunction resuelto ({limite:g} °C)."
    )
    return {
        "estado": estado,
        "justificacion": justificacion,
        "evidencias_utilizadas": requeridas,
        "reglas_aplicadas": [dict(regla)],
        "parametros_utilizados": {},
        "valores_evaluacion": {
            "temperatura_maxima_cpu": temperatura,
            "cpu_tjunction_limit": limite,
        },
    }


def evaluar_hipotesis(hipotesis, evidencias, workload=None, parametros=None):
    """Evalúa hipótesis sin modificar sus entidades de origen."""
    del workload, parametros
    resultado = {}
    for hypothesis_id, item in (hipotesis or {}).items():
        regla = _regla_para(item)
        if regla is not None:
            problema_cobertura, cobertura_revisada = _problema_cobertura(
                regla,
                evidencias,
            )
            if problema_cobertura is not None:
                evaluacion = {
                    "estado": "NO_EVALUABLE",
                    "justificacion": problema_cobertura,
                    "evidencias_utilizadas": [
                        item.get("evidencia")
                        for item in cobertura_revisada
                    ],
                    "reglas_aplicadas": [dict(regla)],
                    "parametros_utilizados": {},
                    "cobertura_revisada": cobertura_revisada,
                }
            elif regla.get("modo_evaluacion") == "ocupacion_p95":
                evaluacion = _evaluar_ocupacion_p95(item, evidencias, regla)
            elif regla.get("modo_evaluacion") == "limite_termico_gpu":
                evaluacion = _evaluar_limite_termico_gpu(
                    item,
                    evidencias,
                    regla,
                )
            elif regla.get("modo_evaluacion") == "limite_termico_cpu":
                evaluacion = _evaluar_cpu_tjunction(
                    item,
                    evidencias,
                    regla,
                )
            elif regla.get("modo_evaluacion") == "observacion_umbral":
                evaluacion = _evaluar_observacion_por_umbral(
                    item,
                    evidencias,
                    regla,
                )
            elif regla.get("modo_evaluacion") == "capacidad":
                evaluacion = _evaluar_capacidad(item, evidencias, regla)
            else:
                evaluacion = _evaluar_generica(item, evidencias)
            if (
                problema_cobertura is None
                and cobertura_revisada
            ):
                evaluacion["cobertura_revisada"] = cobertura_revisada
        else:
            evaluacion = _evaluar_generica(item, evidencias)
        if evaluacion.get("estado") not in ESTADOS_VALIDOS:
            raise ValueError(f"Estado de evaluación no válido: {evaluacion.get('estado')}")
        resultado[hypothesis_id] = {
            "hipotesis": deepcopy(item),
            **evaluacion,
        }
    return resultado
