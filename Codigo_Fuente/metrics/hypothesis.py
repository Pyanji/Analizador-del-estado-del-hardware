"""
Generación de hipótesis diagnósticas a partir de Evidencias.

Principio:
    Una evidencia puede contribuir a una hipótesis, pero una evidencia
    aislada no constituye por sí misma una hipótesis diagnóstica.

Este módulo no:
    - resuelve parámetros;
    - inventa límites térmicos; R-0003 usa únicamente límites resueltos;
    - interpreta causalidad térmica;
    - usa REFRESH_RATE como objetivo de FPS;
    - inventa objetivos de rendimiento;
    - realiza evaluación ni diagnóstico.

Con las reglas actuales se formulan hipótesis de presión de VRAM basada en su
P95 y llegada a límites térmicos resueltos. El máximo de RAM próximo a su
capacidad se conserva como observación de pico, separada de una posible presión
física sostenida, que aún no tiene un criterio calibrado.
También se generan observaciones de picos próximos a la capacidad de VRAM,
ocupación P95 alta de CPU, GPU o un subproceso lógico, indicador PROCHOT y
margen bajo de memoria comprometida. Las observaciones no afirman causalidad
ni identifican por sí solas una avería o un cuello de botella.
"""

from __future__ import annotations

import math
from copy import deepcopy
from uuid import uuid4

from metrics.rule_catalog import (
    CATALOGO_REGLAS,
    MARGEN_CRITICO_MEMORIA_MB,
    REGLAS_INFERENCIA,
    VERSION_CATALOGO_TIPOS,
)

VERSION = "1.9.0"

# Alias de compatibilidad para código externo que aún importe esta constante.
MARGEN_CRITICO_MB = MARGEN_CRITICO_MEMORIA_MB


def _numero_valido(valor):
    """Filtra y descarta booleanos, NaN e infinitos, asegurando números finitos."""
    if isinstance(valor, bool):
        return False
    return isinstance(valor, (int, float)) and math.isfinite(valor)


def _valor_evidencia(evidencias, identificador):
    evidencia = evidencias.get(identificador)
    if not isinstance(evidencia, dict):
        return None
    contenido = evidencia.get("contenido")
    if not isinstance(contenido, dict):
        return None
    valor = contenido.get("valor")
    return valor if _numero_valido(valor) else None


def _parametro_resuelto(parametros, nombre):
    return (
        isinstance(parametros, dict)
        and nombre in parametros
        and isinstance(parametros[nombre], dict)
        and parametros[nombre].get("status") == "RESUELTO"
        and _numero_valido(parametros[nombre].get("value"))
    )


def _snapshot_evidencia(evidencia):
    """Conserva una copia trazable sin modificar la evidencia original."""
    return deepcopy(evidencia)


def _snapshot_parametro(parametro):
    """Conserva solo metadatos existentes del parámetro."""
    campos = (
        "identificador",
        "value",
        "unit",
        "status",
        "dependencia",
        "origen",
        "source",
        "source_type",
        "source_url",
        "hardware_match",
        "derivation_method",
        "sample_count",
        "estimate_mean",
        "estimate_std",
        "fuente_hardware",
    )
    return {
        campo: parametro.get(campo)
        for campo in campos
        if campo in parametro
    }


def _crear_hipotesis(regla, evidencias, parametros, evidencia_ids):
    return {
        "id": f"local::{uuid4()}",
        "id_regla": regla["id_regla"],
        "version_regla": regla["version_regla"],
        "tipo": regla["tipo_hipotesis"],
        "sujeto": regla["sujeto_evaluado"],
        "proposicion": regla["descripcion"],
        "evidencias_origen": list(evidencia_ids),
        "contexto_formulacion": {
            "regla": {
                "id_regla": regla["id_regla"],
                "version_regla": regla["version_regla"],
                "version_catalogo_tipos": regla[
                    "version_catalogo_tipos"
                ],
            },
            "evidencias": [
                _snapshot_evidencia(evidencias[eid]) for eid in evidencia_ids
            ],
            "parametros": {
                nombre: _snapshot_parametro(parametros[nombre])
                for nombre in regla["parametros_evaluados"]
            },
        },
    }


def _generar_r0001(evidencias, parametros):
    regla = REGLAS_INFERENCIA["R-0001"]
    parametro = "VRAM_CAPACITY"
    usados_id = "E-VRAM-USED-P95"
    capacidad_id = "E-VRAM-CAPACITY"

    if not _parametro_resuelto(parametros, parametro):
        return None

    usados = _valor_evidencia(evidencias, usados_id)
    capacidad_evidencia = _valor_evidencia(evidencias, capacidad_id)
    capacidad_parametro = parametros[parametro]["value"]

    if usados is None or capacidad_evidencia is None:
        return None

    if capacidad_evidencia != capacidad_parametro:
        return None

    # Verificación estricta con protección analítica contra desbordamiento
    margen = CATALOGO_REGLAS["R-0001"]["umbral"]
    if usados < (capacidad_parametro - margen):
        return None

    return _crear_hipotesis(
        regla, evidencias, parametros, [usados_id, capacidad_id]
    )


def _generar_r0010(evidencias, parametros):
    """Formula una observación si el pico de VRAM roza la capacidad."""
    regla = REGLAS_INFERENCIA["R-0010"]
    parametro = "VRAM_CAPACITY"
    usados_id = "E-VRAM-USED-MAX"
    capacidad_id = "E-VRAM-CAPACITY"

    if not _parametro_resuelto(parametros, parametro):
        return None

    usados = _valor_evidencia(evidencias, usados_id)
    capacidad_evidencia = _valor_evidencia(evidencias, capacidad_id)
    capacidad_parametro = parametros[parametro]["value"]

    if usados is None or capacidad_evidencia is None:
        return None
    if capacidad_evidencia != capacidad_parametro:
        return None
    if usados < (capacidad_parametro - regla["umbral"]):
        return None

    return _crear_hipotesis(
        regla, evidencias, parametros, [usados_id, capacidad_id]
    )


def _generar_r0002(evidencias, parametros):
    """Marca un pico de RAM cercano a capacidad, no presión sostenida."""
    regla = REGLAS_INFERENCIA["R-0002"]
    parametro = "RAM_CAPACITY"
    usados_id = "E-RAM-USED-MAX"
    capacidad_id = "E-RAM-CAPACITY"

    if not _parametro_resuelto(parametros, parametro):
        return None

    usados = _valor_evidencia(evidencias, usados_id)
    capacidad_evidencia = _valor_evidencia(evidencias, capacidad_id)
    capacidad_parametro = parametros[parametro]["value"]

    if usados is None or capacidad_evidencia is None:
        return None

    if capacidad_evidencia != capacidad_parametro:
        return None

    # Verificación estricta con protección analítica contra desbordamiento
    margen = CATALOGO_REGLAS["R-0002"]["umbral"]
    if usados < (capacidad_parametro - margen):
        return None

    return _crear_hipotesis(
        regla, evidencias, parametros, [usados_id, capacidad_id]
    )


def _generar_r0003(evidencias, parametros):
    regla = REGLAS_INFERENCIA["R-0003"]
    pares = (
        ("E-GPU-EDGE-TEMP-MAX", "E-GPU-EDGE-LIMIT"),
        ("E-GPU-HOTSPOT-TEMP-MAX", "E-GPU-HOTSPOT-LIMIT"),
    )

    evidencias_activadoras = []
    for temperatura_id, limite_id in pares:
        temperatura = _valor_evidencia(evidencias, temperatura_id)
        limite = _valor_evidencia(evidencias, limite_id)
        if (
            temperatura is not None
            and limite is not None
            and temperatura >= limite
        ):
            evidencias_activadoras.extend((temperatura_id, limite_id))

    if not evidencias_activadoras:
        return None

    return _crear_hipotesis(
        regla,
        evidencias,
        parametros,
        evidencias_activadoras,
    )


def _generar_r0004(evidencias, parametros):
    """Formula una observación de alta ocupación CPU desde su P95."""
    del parametros
    evidencia_id = "E-CPU-USAGE-P95"
    valor = _valor_evidencia(evidencias, evidencia_id)
    regla = REGLAS_INFERENCIA["R-0004"]
    if valor is None or valor < regla["umbral"]:
        return None
    return _crear_hipotesis(
        regla, evidencias, {}, [evidencia_id]
    )


def _generar_r0005(evidencias, parametros):
    """Formula una hipótesis térmica sólo con el límite CPU resuelto."""
    regla = REGLAS_INFERENCIA["R-0005"]
    parametro = "CPU_TJUNCTION_LIMIT"
    temperatura_id = "E-CPU-TEMP-MAX"
    limite_id = "E-CPU-TJUNCTION-LIMIT"

    if not _parametro_resuelto(parametros, parametro):
        return None

    temperatura = _valor_evidencia(evidencias, temperatura_id)
    limite_evidencia = _valor_evidencia(evidencias, limite_id)
    limite_parametro = parametros[parametro]["value"]

    if temperatura is None or limite_evidencia is None:
        return None
    if limite_evidencia != limite_parametro or temperatura < limite_parametro:
        return None

    return _crear_hipotesis(
        regla,
        evidencias,
        parametros,
        [temperatura_id, limite_id],
    )


def _generar_r0006(evidencias, parametros):
    """Formula una observación de alta ocupación GPU desde su P95."""
    del parametros
    evidencia_id = "E-GPU-USAGE-P95"
    valor = _valor_evidencia(evidencias, evidencia_id)
    regla = REGLAS_INFERENCIA["R-0006"]
    if valor is None or valor < regla["umbral"]:
        return None
    return _crear_hipotesis(
        regla, evidencias, {}, [evidencia_id]
    )


def _generar_observacion_por_umbral(evidencias, regla_id):
    regla = REGLAS_INFERENCIA[regla_id]
    evidencia_id = regla["evidencias_requeridas"][0]
    valor = _valor_evidencia(evidencias, evidencia_id)
    if valor is None or valor < regla["umbral"]:
        return None
    return _crear_hipotesis(regla, evidencias, {}, [evidencia_id])


def generar_hipotesis(evidencias, parametros=None):
    """Formula únicamente hipótesis sustentables con el contrato actual."""
    evidencias = evidencias if isinstance(evidencias, dict) else {}
    parametros = parametros if isinstance(parametros, dict) else {}

    salida = {}

    for generador in (
        _generar_r0001,
        _generar_r0002,
        _generar_r0003,
        _generar_r0010,
    ):
        resultado = generador(evidencias, parametros)
        if resultado is not None:
            salida[resultado["id"]] = resultado

    for generador in (_generar_r0004, _generar_r0005, _generar_r0006):
        resultado = generador(evidencias, parametros)
        if resultado is not None:
            salida[resultado["id"]] = resultado

    for regla_id in ("R-0007", "R-0008", "R-0009", "R-0012"):
        resultado = _generar_observacion_por_umbral(evidencias, regla_id)
        if resultado is not None:
            salida[resultado["id"]] = resultado

    return salida
