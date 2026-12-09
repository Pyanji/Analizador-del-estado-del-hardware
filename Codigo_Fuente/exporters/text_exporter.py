"""Exportación textual de resultados ya producidos por el análisis."""

from datetime import datetime
import math
import re

from metrics.rule_catalog import MARGEN_CRITICO_MEMORIA_MB, REGLAS_EVALUACION
from metrics.temporal import FRAME_TIME_THRESHOLD_MS


def _format_inventory_timestamp(value):
    """Muestra la fecha de recogida en hora local: HH:MM DD/MM/AAAA."""
    if not isinstance(value, str) or not value.strip():
        return None

    try:
        timestamp = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if timestamp.tzinfo is not None:
            timestamp = timestamp.astimezone()
        return timestamp.strftime("%H:%M %d/%m/%Y")
    except (TypeError, ValueError, OverflowError):
        return None


def _fmt(stats, key, field="avg", suffix=""):
    value = stats.get(key, {}).get(field)
    if value is None:
        return "NO DISPONIBLE"

    try:
        number = float(value)
        if not __import__("math").isfinite(number):
            return "NO DISPONIBLE"
        return f"{number:.2f}{suffix}"
    except (TypeError, ValueError, OverflowError):
        return "NO DISPONIBLE"


def _fmt_if_sampled(stats, key, field="avg", suffix=""):
    """Formatea un sensor solo si contiene muestras numéricas válidas."""
    sensor = stats.get(key, {}) if isinstance(stats, dict) else {}
    if not isinstance(sensor, dict):
        return "NO DISPONIBLE"

    samples = sensor.get("array")
    try:
        if samples is None or len(samples) == 0:
            return "NO DISPONIBLE"
    except TypeError:
        return "NO DISPONIBLE"

    return _fmt(stats, key, field, suffix)


def _format_duration(seconds):
    if seconds is None:
        return "NO DISPONIBLE"

    try:
        import math

        number = float(seconds)
        if not math.isfinite(number):
            return "NO DISPONIBLE"
        total = max(0, int(round(number)))
    except (TypeError, ValueError, OverflowError):
        return "NO DISPONIBLE"

    hours, remainder = divmod(total, 3600)
    minutes, seconds_remainder = divmod(remainder, 60)

    if hours:
        return f"{hours} h {minutes:02d} min {seconds_remainder:02d} s"
    return f"{minutes} min {seconds_remainder:02d} s"


def _format_play_duration(seconds):
    """Duración legible en horas/minutos, sin el detalle de segundos."""
    try:
        total_minutes = max(0, int(float(seconds) // 60))
    except (TypeError, ValueError, OverflowError):
        return "NO DISPONIBLE"
    hours, minutes = divmod(total_minutes, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    return f"{minutes} min"


def _finite_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _presentmon_process(data):
    """Devuelve el ejecutable si aparece en el título del sensor HWiNFO."""
    selected = data.get("_sensores_seleccionados", {}) if isinstance(data, dict) else {}
    if not isinstance(selected, dict):
        return None
    for key in ("frametime_p99", "frametime", "fps"):
        sensor = selected.get(key)
        label = sensor.get("column") if isinstance(sensor, dict) else None
        if not isinstance(label, str):
            continue
        match = re.search(r"\(([^()]+\.exe)\)\s*$", label, flags=re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def _format_capacity_gb(value_mb):
    value = _finite_number(value_mb)
    if value is None:
        return "NO DISPONIBLE"
    value_gb = value / 1024.0
    nearest_integer = round(value_gb)
    if abs(value_gb - nearest_integer) < 0.05:
        return f"{nearest_integer} GB"
    return f"{value_gb:.1f} GB".replace(".", ",")


def _format_used_capacity(stats, stat_key, capacity_mb):
    used = _finite_number(stats.get(stat_key, {}).get("max"))
    capacity = _finite_number(capacity_mb)
    if used is None or capacity is None or capacity <= 0:
        return "NO DISPONIBLE"
    percentage = 100.0 * used / capacity
    return (
        f"{used / 1024.0:.2f}/{capacity / 1024.0:.2f} GB "
        f"({percentage:.1f} %)"
    ).replace(".", ",")


def _vram_near_limit_counts(stats, hardware):
    sensor = stats.get("vram_used", {})
    values = sensor.get("array") if isinstance(sensor, dict) else None
    capacity = _finite_number(_param_value(hardware, "VRAM_CAPACITY"))
    if values is None or capacity is None:
        return None
    try:
        valid = [_finite_number(value) for value in values]
        valid = [value for value in valid if value is not None]
    except TypeError:
        return None
    if not valid:
        return None
    threshold = capacity - MARGEN_CRITICO_MEMORIA_MB
    near_limit = sum(value >= threshold for value in valid)
    return near_limit, len(valid)


def _game_event_summary(eventos):
    if not isinstance(eventos, list):
        return None
    valid_relations = {
        "DENTRO",
        "ATRAVIESA_INICIO",
        "ATRAVIESA_FIN",
        "ATRAVIESA_AMBOS",
        "FUERA",
    }
    if any(
        isinstance(item, dict)
        and item.get("periodo_analizado") not in valid_relations
        for item in eventos
    ):
        return None
    relevant = [
        item for item in eventos
        if isinstance(item, dict) and item.get("periodo_analizado") in {
            "DENTRO",
            "ATRAVIESA_INICIO",
            "ATRAVIESA_FIN",
            "ATRAVIESA_AMBOS",
        }
    ]
    severe = 0
    for event in relevant:
        event_stats = event.get("estadisticas", {})
        maximum = _finite_number(
            event_stats.get("max_ms") if isinstance(event_stats, dict) else None
        )
        if maximum is not None and maximum > 300:
            severe += 1
    return len(relevant), severe


def _temperature_assessment(stats, hardware):
    cpu_max = _finite_number(stats.get("cpu_temp", {}).get("max"))
    gpu_edge = _finite_number(stats.get("gpu_temp", {}).get("max"))
    gpu_hotspot = _finite_number(stats.get("gpu_hotspot_temp", {}).get("max"))
    cpu_limit = _finite_number(_param_value(hardware, "CPU_TJUNCTION_LIMIT"))
    edge_limit = _finite_number(_param_value(hardware, "GPU_EDGE_LIMIT"))
    hotspot_limit = _finite_number(_param_value(hardware, "GPU_HOTSPOT_LIMIT"))

    checks = []
    margins = []
    missing = []
    for label, temperature, limit in (
        ("CPU", cpu_max, cpu_limit),
        ("GPU principal", gpu_edge, edge_limit),
        ("GPU punto más caliente", gpu_hotspot, hotspot_limit),
    ):
        if temperature is None or limit is None:
            missing.append(label)
        else:
            margin = limit - temperature
            checks.append((label, margin > 0))
            margins.append(margin)

    reached = [label for label, below_limit in checks if not below_limit]
    if reached:
        return "Se alcanzó o superó la referencia térmica en: " + ", ".join(reached) + "."
    if missing and checks:
        return (
            "Las temperaturas disponibles están por debajo de sus referencias; "
            "faltan datos de: " + ", ".join(missing) + "."
        )
    if missing:
        return "No hay datos suficientes para valorar las temperaturas."
    if margins:
        return (
            "Temperaturas por debajo de sus referencias; la menor distancia "
            f"observada fue {min(margins):.1f} °C."
        )
    return "No hay datos suficientes para valorar las temperaturas."


def _hardware_lines(hardware):
    if not isinstance(hardware, dict):
        return ["* Contexto de hardware: NO DISPONIBLE"]

    identification = hardware.get("identificacion", {})
    parameters = hardware.get("parametros", {})
    if not isinstance(identification, dict):
        identification = {}
    if not isinstance(parameters, dict):
        parameters = {}

    lines = []

    for component, label in (
        ("cpu", "Procesador (CPU)"),
        ("gpu", "Tarjeta gráfica (GPU)"),
    ):
        detail = identification.get(component, {})
        if isinstance(detail, dict) and detail.get("name"):
            name = str(detail["name"])
            name = name.replace("(R)", "").replace("(TM)", "")
            name = " ".join(name.split())
            lines.append(f"* {label}: {name}")

    ram = parameters.get("RAM_CAPACITY", {})
    ram_value = ram.get("value") if isinstance(ram, dict) else None
    if ram_value is not None:
        lines.append(f"* Memoria RAM: {_format_capacity_gb(ram_value)}")

    vram = parameters.get("VRAM_CAPACITY", {})
    vram_value = vram.get("value") if isinstance(vram, dict) else None
    if vram_value is not None:
        gpu_line_index = next(
            (index for index, line in enumerate(lines) if line.startswith("* Tarjeta gráfica (GPU):")),
            None,
        )
        if gpu_line_index is not None:
            lines[gpu_line_index] += f" ({_format_capacity_gb(vram_value)} VRAM)"

    return lines or ["* Contexto de hardware: NO DISPONIBLE"]


def _param_value(hardware, key):
    if not isinstance(hardware, dict):
        return None

    parameters = hardware.get("parametros", {})
    if not isinstance(parameters, dict):
        return None

    parameter = parameters.get(key, {})
    if not isinstance(parameter, dict):
        return None

    return parameter.get("value")


def _param_fmt(hardware, key, suffix="", decimals=1):
    value = _param_value(hardware, key)
    if value is None:
        return "NO RESUELTO"

    try:
        import math

        number = float(value)
        if not math.isfinite(number):
            return "NO DISPONIBLE"
        return f"{number:.{decimals}f}{suffix}"
    except (TypeError, ValueError, OverflowError):
        return "NO DISPONIBLE"


def _margin_fmt(
    hardware,
    stats,
    parameter_key,
    stat_key,
    suffix="",
    decimals=1,
):
    limit = _param_value(hardware, parameter_key)
    observed = stats.get(stat_key, {}).get("max")

    if limit is None or observed is None:
        return "NO DISPONIBLE"

    try:
        margin = float(limit) - float(observed)
        if not math.isfinite(margin):
            return "NO DISPONIBLE"
        return f"{margin:.{decimals}f}{suffix}"
    except (TypeError, ValueError, OverflowError):
        return "NO DISPONIBLE"


def _criterio_comparado(label, observed, threshold, unit):
    """Resume un valor frente al umbral usado por una regla activa."""
    try:
        value = float(observed)
        limit = float(threshold)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(value) or not math.isfinite(limit):
        return None
    outcome = "alcanza el criterio" if value >= limit else "queda por debajo"
    return (
        f"{label}: {value:.2f}{unit} frente a {limit:.2f}{unit} "
        f"({outcome})"
    )


def _criterios_cuantitativos_no_activados(stats, hardware):
    """Muestra las señales principales que no alcanzaron sus criterios."""
    stats = stats if isinstance(stats, dict) else {}
    output = []

    def add_comparison(label, observed, threshold, unit):
        line = _criterio_comparado(label, observed, threshold, unit)
        if line:
            output.append(line)

    vram_capacity = _param_value(hardware, "VRAM_CAPACITY")
    ram_capacity = _param_value(hardware, "RAM_CAPACITY")
    memory_margin = REGLAS_EVALUACION.get("R-0001", {}).get("umbral")
    if vram_capacity is not None and memory_margin is not None:
        vram_limit = float(vram_capacity) - float(memory_margin)
        add_comparison(
            "VRAM P95",
            stats.get("vram_used", {}).get("p95"),
            vram_limit,
            " MB",
        )
        add_comparison(
            "VRAM máximo",
            stats.get("vram_used", {}).get("max"),
            vram_limit,
            " MB",
        )
    if ram_capacity is not None:
        ram_margin = REGLAS_EVALUACION.get("R-0002", {}).get("umbral")
        if ram_margin is not None:
            add_comparison(
                "RAM máxima",
                stats.get("ram_used", {}).get("max"),
                float(ram_capacity) - float(ram_margin),
                " MB",
            )

    add_comparison(
        "CPU uso P95",
        stats.get("cpu_usage", {}).get("p95"),
        REGLAS_EVALUACION.get("R-0004", {}).get("umbral"),
        " %",
    )
    add_comparison(
        "CPU subproceso más ocupado P95",
        stats.get("cpu_thread_usage", {}).get("p95"),
        REGLAS_EVALUACION.get("R-0007", {}).get("umbral"),
        " %",
    )
    add_comparison(
        "GPU uso P95",
        stats.get("gpu_usage", {}).get("p95"),
        REGLAS_EVALUACION.get("R-0006", {}).get("umbral"),
        " %",
    )
    commit = stats.get("memory_commit", {})
    if isinstance(commit, dict):
        add_comparison(
            "Memoria comprometida máxima",
            commit.get("peak_usage_pct"),
            REGLAS_EVALUACION.get("R-0008", {}).get("umbral"),
            " %",
        )

    cpu_limit = _param_value(hardware, "CPU_TJUNCTION_LIMIT")
    if cpu_limit is not None:
        add_comparison(
            "Temperatura CPU máxima",
            stats.get("cpu_temp", {}).get("max"),
            cpu_limit,
            " °C",
        )
    for metric, parameter, label in (
        ("gpu_temp", "GPU_EDGE_LIMIT", "Temperatura GPU Edge máxima"),
        (
            "gpu_hotspot_temp",
            "GPU_HOTSPOT_LIMIT",
            "Temperatura GPU Hotspot máxima",
        ),
    ):
        limit = _param_value(hardware, parameter)
        if limit is not None:
            add_comparison(label, stats.get(metric, {}).get("max"), limit, " °C")

    return output


def _detalle_pico_vram(stats, hardware):
    """Explica el umbral del pico y lo contrasta con P95 y persistencia."""
    sensor = stats.get("vram_used", {})
    capacity = _param_value(hardware, "VRAM_CAPACITY")
    margin = REGLAS_EVALUACION.get("R-0010", {}).get("umbral")
    if not isinstance(sensor, dict) or capacity is None or margin is None:
        return None

    try:
        capacity = float(capacity)
        margin = float(margin)
        maximum = float(sensor.get("max"))
        p95 = float(sensor.get("p95"))
        values = [
            float(value)
            for value in sensor.get("array", [])
            if math.isfinite(float(value))
        ]
    except (TypeError, ValueError, OverflowError):
        return None
    if not all(math.isfinite(value) for value in (capacity, margin, maximum, p95)):
        return None

    threshold = capacity - margin
    near_count = sum(value >= threshold for value in values)
    near_pct = 100.0 * near_count / len(values) if values else None
    peak_relation = (
        f"supera el umbral en {maximum - threshold:g} MB"
        if maximum >= threshold
        else f"queda {threshold - maximum:g} MB bajo el umbral"
    )
    peak_result = (
        f"el máximo es {maximum:g} MB y {peak_relation} "
        f"de {threshold:g} MB (capacidad {capacity:g} − {margin:g} MB); "
        f"margen hasta capacidad: {capacity - maximum:g} MB"
    )
    p95_relation = (
        f"{threshold - p95:g} MB bajo el umbral"
        if p95 < threshold
        else f"{p95 - threshold:g} MB sobre el umbral"
    )
    persistence = f"P95 {p95:g} MB ({p95_relation})"
    if near_pct is not None:
        persistence += (
            f"; {near_count}/{len(values)} muestras cerca del límite "
            f"({near_pct:.2f} %)"
        )
    return f"La observación se activa porque el {peak_result}. {persistence}."


def _hipotesis_lines(diagnostico, stats=None, hardware=None):
    evaluated = diagnostico.get("hipotesis_evaluadas", {})
    lines = []

    if not isinstance(evaluated, dict) or not evaluated:
        lines.append(
            "* Ninguna regla activa formuló una hipótesis en esta captura."
        )
        comparisons = _criterios_cuantitativos_no_activados(stats, hardware)
        if comparisons:
            lines.append("* Comparaciones principales con los criterios del modelo:")
            lines.extend(f"  - {comparison}." for comparison in comparisons)
        else:
            lines.append(
                "* No hay valores suficientes para resumir los criterios "
                "cuantitativos principales."
            )
    else:
        for result in evaluated.values():
            if not isinstance(result, dict):
                continue
            hypothesis = result.get("hipotesis", {})
            if not isinstance(hypothesis, dict):
                hypothesis = {}
            hypothesis_type = hypothesis.get("tipo", "NO DISPONIBLE")
            proposition = hypothesis.get("proposicion", "NO DISPONIBLE")
            estado = result.get("estado")
            if estado == "RESPALDADA":
                lines.append(f"* {hypothesis_type}: {proposition}")
            elif estado == "PARCIALMENTE_RESPALDADA":
                lines.append(f"* {hypothesis_type}: respaldo parcial.")
            elif estado in {"NO_EVALUABLE", "INSUFICIENTEMENTE_SUSTENTADA"}:
                lines.append(f"* {hypothesis_type}: no evaluable.")
            elif estado == "CONTRADICHA":
                lines.append(f"* {hypothesis_type}: no alcanza el criterio.")

            rules = result.get("reglas_aplicadas", [])
            criterion = None
            if isinstance(rules, list):
                criterion = next(
                    (
                        rule.get("criterio")
                        for rule in rules
                        if isinstance(rule, dict) and rule.get("criterio")
                    ),
                    None,
                )
            if criterion:
                lines.append(f"  Criterio: {criterion}.")
            reason = result.get("justificacion")
            if hypothesis_type == "PICO_VRAM_CERCANO_CAPACIDAD_OBSERVADO":
                reason = _detalle_pico_vram(stats or {}, hardware) or reason
            if reason:
                lines.append(f"  Evidencia y evaluación: {reason}")

    reglas_cobertura = diagnostico.get(
        "reglas_no_evaluables_cobertura", []
    )
    if isinstance(reglas_cobertura, list) and reglas_cobertura:
        lines.append("* Reglas no evaluables por cobertura incompleta:")
        for regla in reglas_cobertura:
            if not isinstance(regla, dict):
                continue
            regla_id = regla.get("id_regla", "NO DISPONIBLE")
            tipo = regla.get("tipo_hipotesis", "regla")
            lines.append(f"  - {regla_id} ({tipo}):")
            for ruta in regla.get("rutas_incompletas", []):
                if not isinstance(ruta, list):
                    continue
                for detalle in ruta:
                    if not isinstance(detalle, dict):
                        continue
                    evidencia = detalle.get("evidencia", "evidencia")
                    validas = detalle.get("muestras_validas")
                    totales = detalle.get("muestras_totales")
                    porcentaje = detalle.get("cobertura_pct")
                    if all(
                        isinstance(valor, (int, float))
                        for valor in (validas, totales, porcentaje)
                    ):
                        porcentaje_texto = f"{porcentaje:.2f}".replace(".", ",")
                        lines.append(
                            f"    {evidencia}: {validas}/{totales} muestras "
                            f"({porcentaje_texto} %)."
                        )
                    else:
                        lines.append(
                            f"    {evidencia}: cobertura no comprobable."
                        )
            lines.append(
                "    La cobertura no indica si las muestras válidas están "
                "distribuidas uniformemente durante la captura."
            )

    return lines or ["* No hay evidencia evaluable para resumir hipótesis."]


def _diagnosis_lines(diagnostico):
    """Resume en lenguaje directo las hipótesis respaldadas."""
    evaluated = diagnostico.get("hipotesis_evaluadas", {})
    if not isinstance(evaluated, dict):
        evaluated = {}

    summaries = []
    cpu_thermal_prochot_coincidence = any(
        isinstance(result, dict)
        and result.get("estado") == "RESPALDADA"
        and isinstance(result.get("hipotesis"), dict)
        and result["hipotesis"].get("tipo")
        == "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS"
        for result in evaluated.values()
    )
    cpu_usage_p95 = None
    cpu_thread_usage_p95 = None
    for result in evaluated.values():
        if not isinstance(result, dict) or result.get("estado") != "RESPALDADA":
            continue
        hypothesis = result.get("hipotesis", {})
        values = result.get("valores_evaluacion", {})
        if not isinstance(hypothesis, dict) or not isinstance(values, dict):
            continue
        if hypothesis.get("tipo") == "ALTA_OCUPACION_CPU_OBSERVADA":
            cpu_usage_p95 = values.get("cpu_usage_p95")
        elif hypothesis.get("tipo") == "ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA":
            cpu_thread_usage_p95 = values.get("cpu_thread_usage_p95")

    cpu_and_thread_observed = (
        isinstance(cpu_usage_p95, (int, float))
        and not isinstance(cpu_usage_p95, bool)
        and isinstance(cpu_thread_usage_p95, (int, float))
        and not isinstance(cpu_thread_usage_p95, bool)
    )
    if cpu_and_thread_observed:
        summaries.append(
            "Se observaron simultáneamente alta ocupación de CPU "
            f"(P95: {cpu_usage_p95:g} %) y del subproceso lógico más ocupado "
            f"(P95: {cpu_thread_usage_p95:g} %). Describe carga global y "
            "concentrada; no demuestra que ese subproceso pertenezca al juego "
            "ni que limite el rendimiento."
        )

    for result in evaluated.values():
        if not isinstance(result, dict) or result.get("estado") != "RESPALDADA":
            continue
        hypothesis = result.get("hipotesis", {})
        if not isinstance(hypothesis, dict):
            continue

        kind = hypothesis.get("tipo")
        if cpu_thermal_prochot_coincidence and kind in {
            "LIMITE_TERMICO_CPU_ALCANZADO",
            "INDICADOR_PROCHOT_CPU_OBSERVADO",
        }:
            continue

        if cpu_and_thread_observed and kind in {
            "ALTA_OCUPACION_CPU_OBSERVADA",
            "ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA",
        }:
            continue

        values = result.get("valores_evaluacion", {})
        if not isinstance(values, dict):
            values = {}

        if kind == "PRESION_CAPACIDAD_VRAM":
            percentil = values.get("utilizacion_p95")
            detail = (
                f" (P95: {percentil:g} MB)"
                if isinstance(percentil, (int, float))
                else ""
            )
            summary = (
                "Se observa presión repetida en la parte alta del uso de VRAM"
                f"{detail}."
            )
        elif kind == "PICO_VRAM_CERCANO_CAPACIDAD_OBSERVADO":
            peak = values.get("utilizacion_maxima")
            detail = f" (máximo: {peak:g} MB)" if isinstance(peak, (int, float)) else ""
            summary = (
                "Se observó un pico de uso de VRAM cercano a la capacidad"
                f"{detail}; no demuestra presión sostenida ni causalidad."
            )
        elif kind == "PICO_RAM_CERCANO_CAPACIDAD_OBSERVADO":
            peak = values.get("utilizacion_maxima")
            detail = f" (máximo: {peak:g} MB)" if isinstance(peak, (int, float)) else ""
            summary = (
                "Se observó un pico de uso de RAM cercano a la capacidad"
                f"{detail}; no demuestra presión física sostenida, "
                "paginación activa ni causalidad."
            )
        elif kind == "PRESION_CAPACIDAD_RAM":
            summary = (
                "La regla heredada observó un máximo de RAM próximo a la "
                "capacidad; por sí solo no demuestra presión sostenida."
            )
        elif kind == "LIMITE_TERMICO_GPU_ALCANZADO":
            summary = (
                "Observación: se alcanzó o superó un límite térmico GPU "
                "resuelto; esto no confirma una limitación de rendimiento "
                "ni su causa."
            )
        elif kind == "LIMITE_TERMICO_CPU_ALCANZADO":
            summary = (
                "Observación: la temperatura máxima del CPU alcanzó el "
                "límite Tjunction resuelto; esto no confirma una limitación "
                "de rendimiento ni su causa."
            )
        elif kind == "INDICADOR_PROCHOT_CPU_OBSERVADO":
            active = values.get("cpu_prochot_active_samples")
            total = values.get("cpu_prochot_valid_samples")
            pct = values.get("cpu_prochot_active_pct")
            if isinstance(active, (int, float)) and isinstance(total, (int, float)):
                detail = f" en {active:g} de {total:g} muestras válidas"
                if isinstance(pct, (int, float)):
                    detail += f" ({pct:.2f} %)"
            else:
                detail = " en al menos una muestra"
            summary = (
                "HWiNFO registró IA: PROCHOT activo"
                f"{detail}; esto no identifica por sí solo la causa."
            )
        elif kind == "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS":
            count = values.get("cpu_tjunction_prochot_coincident_samples")
            total = values.get("cpu_tjunction_prochot_valid_samples")
            pct = values.get("cpu_tjunction_prochot_coincident_pct")
            detail = ""
            if isinstance(count, (int, float)) and isinstance(total, (int, float)):
                detail = f" en {count:g} de {total:g} muestras válidas"
                if isinstance(pct, (int, float)):
                    detail += f" ({pct:.2f} %)"
            summary = (
                "Coincidieron temperatura CPU en Tjunction e IA: PROCHOT "
                f"activo{detail}; esto no identifica por sí solo la causa "
                "ni confirma una pérdida de rendimiento."
            )
        elif kind == "ALTA_OCUPACION_CPU_OBSERVADA":
            percent = values.get("cpu_usage_p95")
            detail = f" (P95: {percent:g} %)" if isinstance(percent, (int, float)) else ""
            summary = f"Se observó alta ocupación de CPU{detail}; no demuestra por sí sola cuello de botella ni causalidad."
        elif kind == "ALTA_OCUPACION_GPU_OBSERVADA":
            percent = values.get("gpu_usage_p95")
            detail = f" (P95: {percent:g} %)" if isinstance(percent, (int, float)) else ""
            summary = f"Se observó alta ocupación de GPU{detail}; no demuestra por sí sola cuello de botella ni causalidad."
        elif kind == "ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA":
            percent = values.get("cpu_thread_usage_p95")
            detail = f" (P95: {percent:g} %)" if isinstance(percent, (int, float)) else ""
            summary = (
                "Se observó alta ocupación del subproceso lógico más ocupado "
                f"del CPU{detail}; no demuestra por sí sola un cuello de botella."
            )
        elif kind == "MARGEN_COMPROMISO_MEMORIA_BAJO_OBSERVADO":
            percent = values.get("memory_commit_peak_usage_pct")
            available = values.get("available_commit_at_peak_mb")
            physical_available = values.get(
                "physical_memory_available_at_commit_peak_mb"
            )
            detail = (
                f" ({percent:.2f} % del límite)"
                if isinstance(percent, (int, float))
                else ""
            )
            headroom = (
                f"; margen de compromiso en ese punto: {available:g} MB"
                if isinstance(available, (int, float))
                else ""
            )
            physical_context = (
                "; RAM física disponible en ese punto: "
                f"{physical_available:g} MB"
                if isinstance(physical_available, (int, float))
                else ""
            )
            summary = (
                "Se observó poco margen de memoria comprometida"
                f"{detail}{headroom}{physical_context}; este dato físico "
                "aporta contexto y no demuestra paginación activa ni presión "
                "sostenida de RAM."
            )
        else:
            summary = hypothesis.get("proposicion")

        if summary and summary not in summaries:
            summaries.append(summary)

    if summaries:
        return [f"* {summary}" for summary in summaries]

    estados_evaluacion = {
        resultado.get("estado")
        for resultado in evaluated.values()
        if isinstance(resultado, dict)
    }
    if estados_evaluacion.intersection({
        "NO_EVALUABLE",
        "INSUFICIENTEMENTE_SUSTENTADA",
    }):
        return [
            "* No se establece diagnóstico concluyente: faltan datos "
            "suficientes para evaluar una o más hipótesis."
        ]
    if "PARCIALMENTE_RESPALDADA" in estados_evaluacion:
        return [
            "* Hay respaldo parcial, pero no basta para establecer un "
            "diagnóstico concluyente."
        ]
    if diagnostico.get("estado") == "OBSERVACION_RESPALDADA":
        return [
            "* Hay observaciones respaldadas, pero ninguna hipótesis "
            "diagnóstica respaldada."
        ]
    if diagnostico.get("reglas_no_evaluables_cobertura"):
        return [
            "* No se formula una conclusión completa: hay reglas que no "
            "pudieron evaluarse por cobertura insuficiente."
        ]
    return [
        "* Ninguna hipótesis activa obtuvo respaldo con los datos de esta "
        "captura; los episodios temporales no identifican por sí solos una causa."
    ]


def _muestras_temporales_en_periodo(temporal, captura):
    """Cuenta muestras válidas y sobre umbral sin interpolar valores ausentes."""
    if not isinstance(temporal, dict) or not isinstance(captura, dict):
        return None

    times = temporal.get("time", [])
    p99_values = temporal.get("frametime_p99")
    channel = (
        "frametime_p99"
        if isinstance(p99_values, list)
        and any(_finite_number(value) is not None for value in p99_values)
        else "frametime"
    )
    values = temporal.get(channel, [])
    if not isinstance(times, list) or not isinstance(values, list):
        return None
    if not times or not values or len(times) != len(values):
        return None

    start = captura.get("_inicio_analisis_dt")
    end = captura.get("_fin_analisis_dt")
    total = valid = affected = invalid = 0
    for timestamp, value in zip(times, values):
        if timestamp is None or not hasattr(timestamp, "total_seconds"):
            continue
        try:
            if start is not None and timestamp < start:
                continue
            if end is not None and timestamp > end:
                continue
        except (TypeError, ValueError, OverflowError):
            continue

        total += 1
        try:
            numeric = float(value)
        except (TypeError, ValueError, OverflowError):
            invalid += 1
            continue
        if not math.isfinite(numeric):
            invalid += 1
            continue
        valid += 1
        if numeric > FRAME_TIME_THRESHOLD_MS:
            affected += 1

    return {
        "total": total,
        "valid": valid,
        "affected": affected,
        "invalid": invalid,
    }


def _diagnostico_temporal_lines(eventos, temporal, captura):
    """Resume el impacto temporal observado sin atribuirle una causa."""
    if not isinstance(eventos, list):
        return []

    intersecting = [
        event
        for event in eventos
        if isinstance(event, dict)
        and event.get("periodo_analizado") in {
            "DENTRO",
            "ATRAVIESA_INICIO",
            "ATRAVIESA_FIN",
            "ATRAVIESA_AMBOS",
        }
    ]
    if not intersecting:
        return []

    over_300 = 0
    for event in intersecting:
        stats = event.get("estadisticas", {})
        try:
            maximum = float(stats.get("max_ms"))
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(maximum) and maximum > 300:
            over_300 += 1

    summary = (
        f"* Rendimiento observado: {len(intersecting)} episodios de Frame Time; "
        f"{over_300} superaron 300 ms."
    )
    sample_summary = _muestras_temporales_en_periodo(temporal, captura)
    if sample_summary and sample_summary["valid"]:
        valid = sample_summary["valid"]
        affected = sample_summary["affected"]
        percentage = 100.0 * affected / valid
        summary += (
            f" Muestras > {FRAME_TIME_THRESHOLD_MS:g} ms: "
            f"{affected}/{valid} ({percentage:.2f} %)."
        )
    return [
        summary,
        "  Los episodios constatan irregularidades de presentación, pero "
        "no identifican por sí solos su causa.",
    ]


def _resumir_eventos_y_anomalias(
    eventos,
    clasificaciones,
    captura=None,
    temporal=None,
):
    if not isinstance(eventos, list):
        return ["* Eventos temporales: NO DISPONIBLES"]

    intersecting = [
        event
        for event in eventos
        if isinstance(event, dict) and event.get("periodo_analizado") in {
            "DENTRO",
            "ATRAVIESA_INICIO",
            "ATRAVIESA_FIN",
            "ATRAVIESA_AMBOS",
        }
    ]
    over_300_ms = 0
    for event in intersecting:
        statistics = event.get("estadisticas", {})
        try:
            max_ms = float(statistics.get("max_ms"))
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(max_ms) and max_ms > 300:
            over_300_ms += 1

    source_label = (
        captura.get(
            "sensor_eventos_temporales",
            "Frame Time Presented (avg) [ms]",
        )
        if isinstance(captura, dict)
        else "Frame Time Presented (avg) [ms]"
    )

    lines = [
        (
            f"* Episodios de {source_label} > "
            f"{FRAME_TIME_THRESHOLD_MS:g} ms en el periodo analizado: "
            f"{len(intersecting)}"
        ),
        (
            f"  Máximo muestreado > 300 ms: {over_300_ms}/{len(intersecting)}. "
            "Cada episodio agrupa muestras HWiNFO consecutivas, no fotogramas individuales."
        ),
    ]

    sample_summary = _muestras_temporales_en_periodo(temporal, captura)
    if sample_summary and sample_summary["valid"]:
        valid = sample_summary["valid"]
        affected = sample_summary["affected"]
        pct = 100.0 * affected / valid
        lines.append(
            f"* Muestras > {FRAME_TIME_THRESHOLD_MS:g} ms: "
            f"{affected}/{valid} ({pct:.2f} %; porcentaje por muestra HWiNFO)."
        )

    if isinstance(clasificaciones, list):
        event_ids = {
            event.get("id") for event in intersecting if event.get("id") is not None
        }
        relevant = [
            item for item in clasificaciones
            if isinstance(item, dict)
            and (
                not event_ids
                or item.get("evento_id") in event_ids
            )
        ]
        counts = {
            state: sum(item.get("resultado") == state for item in relevant)
            for state in ("TRANSICION_CARGA", "NO_CLASIFICADO", "NO_EVALUABLE")
        }
        lines.append(
            "* R-0011 (firma contrastada con marcas C.T./S.T. en dos capturas): "
            f"{counts['TRANSICION_CARGA']} compatibles, "
            f"{counts['NO_CLASIFICADO']} sin patrón concluyente, "
            f"{counts['NO_EVALUABLE']} no evaluables."
        )
        lines.append(
            "  Validación: coincidió con 13/13 clics C.T. anotados y no apareció "
            "durante 7 estancias S.T.; otros 4 episodios con la firma no tenían "
            "marca C.T. y quedan sin atribución."
        )

    outside = [
        event
        for event in eventos
        if (
            isinstance(event, dict)
            and event.get("periodo_analizado") == "FUERA"
        )
    ]
    if outside:
        lines.append(
            f"* Fuera del recorte y excluidos de conclusiones: {len(outside)} episodios."
        )

    return lines


def _recommendation_lines(recommendations, diagnosis_state=None):
    if recommendations is None:
        return ["* Recomendaciones: NO DISPONIBLES"]

    if isinstance(recommendations, str):
        return [f"* {recommendations}"]

    if isinstance(recommendations, dict):
        # Permite recibir una recomendación individual.
        if any(
            key in recommendations
            for key in ("texto", "recomendacion", "mensaje")
        ):
            recommendations = [recommendations]
        else:
            # Aplana las listas agrupadas por área.
            flattened = []
            for items in recommendations.values():
                if isinstance(items, (list, tuple)):
                    flattened.extend(items)
                elif items is not None:
                    flattened.append(items)
            recommendations = flattened

    if not isinstance(recommendations, (list, tuple)):
        return ["* Recomendaciones: formato no reconocido"]

    lines = []

    for item in recommendations:
        if isinstance(item, str):
            lines.append(f"* {item}")
        elif isinstance(item, dict):
            if item.get("id") == "REC-SYSTEM-001":
                continue
            text = (
                item.get("texto")
                or item.get("recomendacion")
                or item.get("mensaje")
            )
            if text:
                lines.append(f"* {text}")

    if lines:
        return lines
    if diagnosis_state == "OBSERVACION_RESPALDADA":
        return [
            "* No se justifica cambiar componentes con los datos de esta sesión."
        ]
    return [
        "* No se detectó un ajuste concreto que recomendar con estos datos."
    ]


def _player_diagnosis_lines(diagnostico):
    """Presenta hallazgos respaldados en lenguaje breve y no causal."""
    evaluated = diagnostico.get("hipotesis_evaluadas", {})
    if not isinstance(evaluated, dict):
        return []

    backed = {}
    for result in evaluated.values():
        if not isinstance(result, dict) or result.get("estado") != "RESPALDADA":
            continue
        hypothesis = result.get("hipotesis", {})
        if not isinstance(hypothesis, dict):
            continue
        kind = hypothesis.get("tipo")
        if kind:
            values = result.get("valores_evaluacion", {})
            backed[kind] = values if isinstance(values, dict) else {}

    lines = []
    cpu_and_thread = {
        "ALTA_OCUPACION_CPU_OBSERVADA",
        "ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA",
    }.issubset(backed)
    if cpu_and_thread:
        cpu_pct = backed["ALTA_OCUPACION_CPU_OBSERVADA"].get("cpu_usage_p95")
        thread_pct = backed["ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA"].get(
            "cpu_thread_usage_p95"
        )
        detail = (
            f" (CPU: {cpu_pct:g} %; procesador lógico más ocupado: "
            f"{thread_pct:g} %"
            ", una unidad interna de ejecución)"
            if isinstance(cpu_pct, (int, float))
            and isinstance(thread_pct, (int, float))
            else ""
        )
        lines.append(
            "* Se registró una carga alta de CPU, concentrada también en un "
            f"procesador lógico{detail}; esto no confirma que limite el juego."
        )
    else:
        cpu_values = backed.get("ALTA_OCUPACION_CPU_OBSERVADA", {})
        cpu_pct = cpu_values.get("cpu_usage_p95") if isinstance(cpu_values, dict) else None
        if isinstance(cpu_pct, (int, float)):
            lines.append(
                f"* Se observó una carga alta de CPU ({cpu_pct:g} % en el tramo alto); "
                "por sí sola no confirma que limite el juego."
            )
        thread_values = backed.get(
            "ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA", {}
        )
        thread_pct = (
            thread_values.get("cpu_thread_usage_p95")
            if isinstance(thread_values, dict)
            else None
        )
        if isinstance(thread_pct, (int, float)):
            lines.append(
                f"* Un procesador lógico (unidad interna de ejecución) registró "
                f"una carga alta ({thread_pct:g} % en el tramo alto); no identifica "
                "necesariamente una tarea concreta del juego."
            )

    gpu_values = backed.get("ALTA_OCUPACION_GPU_OBSERVADA", {})
    gpu_pct = gpu_values.get("gpu_usage_p95") if isinstance(gpu_values, dict) else None
    if isinstance(gpu_pct, (int, float)):
        lines.append(
            f"* Se observó una carga alta de GPU ({gpu_pct:g} % en el tramo alto); "
            "por sí sola no confirma un límite de rendimiento."
        )

    if "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS" in backed:
        values = backed["CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS"]
        count = values.get("cpu_tjunction_prochot_coincident_samples")
        total = values.get("cpu_tjunction_prochot_valid_samples")
        detail = f" en {count:g} de {total:g} muestras válidas" if isinstance(count, (int, float)) and isinstance(total, (int, float)) else ""
        lines.append(
            "* Coincidieron la referencia térmica de la CPU y una señal de "
            f"protección del procesador{detail}; no se confirma por ello una "
            "pérdida de rendimiento."
        )
    else:
        if "LIMITE_TERMICO_CPU_ALCANZADO" in backed:
            lines.append(
                "* La CPU alcanzó la referencia térmica registrada; esto no "
                "confirma por sí solo una pérdida de rendimiento."
            )
        if "INDICADOR_PROCHOT_CPU_OBSERVADO" in backed:
            lines.append(
                "* HWiNFO registró una señal de protección del procesador; "
                "la captura no identifica por sí sola la causa."
            )
    if "LIMITE_TERMICO_GPU_ALCANZADO" in backed:
        lines.append(
            "* La GPU alcanzó una referencia térmica estimada por HWiNFO; "
            "esto no confirma por sí solo una pérdida de rendimiento."
        )

    if "PRESION_CAPACIDAD_VRAM" in backed:
        lines.append(
            "* El uso de VRAM permaneció alto en la zona superior de la sesión; "
            "no demuestra que causara los picos registrados en las mediciones."
        )
    elif "PICO_VRAM_CERCANO_CAPACIDAD_OBSERVADO" in backed:
        lines.append(
            "* La VRAM se acercó a su capacidad en un pico; no se ha confirmado "
            "que coincidiera con los picos registrados en las mediciones."
        )

    if "PRESION_CAPACIDAD_RAM" in backed:
        lines.append(
            "* La regla de RAM detectó valores próximos a la capacidad; esto "
            "no basta para confirmar presión sostenida."
        )
    elif "PICO_RAM_CERCANO_CAPACIDAD_OBSERVADO" in backed:
        lines.append(
            "* La RAM se acercó a su capacidad en un pico; no demuestra "
            "paginación activa ni que causara los picos registrados en las mediciones."
        )
    if "MARGEN_COMPROMISO_MEMORIA_BAJO_OBSERVADO" in backed:
        lines.append(
            "* Se observó poco margen de memoria comprometida; esto no confirma "
            "paginación activa ni presión de RAM física."
        )

    return lines


def generate_text_report(
    data,
    stats,
    diagnostico,
    output_path,
    hardware=None,
    workload=None,
    eventos_temporales=None,
    clasificaciones_r0011=None,
    recomendaciones=None,
    source_filename=None,
):
    stats = stats if isinstance(stats, dict) else {}
    diagnostico = diagnostico if isinstance(diagnostico, dict) else {}
    captura = data.get("_captura", {}) if isinstance(data, dict) else {}
    if not isinstance(captura, dict):
        captura = {}

    duration = captura.get("duracion_analizada_seg")
    if duration is None:
        duration = captura.get("duracion_captura_seg")

    refresh_rate = _param_value(hardware, "REFRESH_RATE")
    fps = _finite_number(stats.get("fps", {}).get("avg"))
    ram_capacity = _param_value(hardware, "RAM_CAPACITY")
    vram_capacity = _param_value(hardware, "VRAM_CAPACITY")
    ram_used = _finite_number(stats.get("ram_used", {}).get("max"))
    ram_cap = _finite_number(ram_capacity)
    vram_used = _finite_number(stats.get("vram_used", {}).get("max"))
    vram_p95 = _finite_number(stats.get("vram_used", {}).get("p95"))
    vram_cap = _finite_number(vram_capacity)
    cpu_average = _finite_number(stats.get("cpu_usage", {}).get("avg"))
    gpu_average = _finite_number(stats.get("gpu_usage", {}).get("avg"))
    episode_summary = _game_event_summary(eventos_temporales)
    temperature_status = _temperature_assessment(stats, hardware)
    component_usage_lines = [
        "* Carga media de componentes: "
        + (f"CPU {cpu_average:.1f} %" if cpu_average is not None else "CPU no disponible")
        + "; "
        + (f"GPU {gpu_average:.1f} %." if gpu_average is not None else "GPU no disponible."),
        "  Estos promedios describen la sesión; por sí solos no identifican un límite de rendimiento.",
    ]

    lines = [
        "======================================================================",
        "         RESUMEN DE RENDIMIENTO DE TU PC EN JUEGO",
        "======================================================================",
        "",
        "RESULTADO EN POCAS LÍNEAS",
        "----------------------------------------------------------------------",
        f"* Temperaturas: {temperature_status}",
    ]
    if ram_used is not None and ram_cap is not None and ram_cap > 0:
        ram_pct = 100.0 * ram_used / ram_cap
        ram_free = max(0.0, ram_cap - ram_used) / 1024.0
        lines.append(
            f"* RAM: máximo registrado {ram_pct:.1f} %; "
            f"quedaron {ram_free:.1f} GB libres."
        )
    if episode_summary is None:
        lines.append("* Fluidez: no evaluable con esta captura.")
    elif episode_summary[0] == 0:
        lines.append("* Fluidez: no se registraron picos de tiempo de imagen con este criterio.")
    else:
        lines.append(
            f"* Fluidez: se registraron {episode_summary[0]} picos en las "
            "mediciones del tiempo de imagen."
        )
        lines.append("* Esta medición no permite saber cuántos se notaron al jugar.")
    lines.extend([
        "",
        "1. TU EQUIPO",
        "----------------------------------------------------------------------",
        *_hardware_lines(hardware),
    ])
    if source_filename:
        lines.append(f"* Archivo analizado: {source_filename}")
    lines.append("* Juego, fecha, resolución y ajustes gráficos: no registrados en el CSV.")
    refresh = _finite_number(refresh_rate)
    if refresh is not None:
        lines.append(f"* Monitor: {refresh:g} Hz")
    lines.append(f"* Tiempo analizado: {_format_play_duration(duration)}")

    lines.extend([
        "",
        "2. FLUIDEZ Y ESTABILIDAD",
        "----------------------------------------------------------------------",
    ])
    if fps is not None:
        fps_line = f"* Rendimiento medio: {fps:.1f} FPS"
        lines.append(fps_line)

    if episode_summary is None:
        lines.append("* Picos registrados: no evaluables con esta captura.")
    else:
        episode_count, severe_count = episode_summary
        lines.append(
            f"* Picos registrados: {episode_count}; en {severe_count} hubo al "
            "menos una medición superior a 0,3 s."
        )
        if episode_count:
            lines.append("* La medición no confirma que estos picos se percibieran como pausas al jugar.")
        else:
            lines.append("* No se registraron picos por encima del umbral.")

    frame_time_quality = _muestras_temporales_en_periodo(
        data.get("_temporal_completa", {}) if isinstance(data, dict) else {},
        captura,
    )
    if (
        isinstance(frame_time_quality, dict)
        and frame_time_quality.get("total", 0) > 0
        and frame_time_quality.get("valid", 0) < frame_time_quality.get("total", 0)
    ):
        lines.append(
            "* Muestras válidas del tiempo de presentación (Frame Time): "
            f"{frame_time_quality['valid']}/{frame_time_quality['total']} "
            f"muestras válidas; {frame_time_quality['invalid']} no válidas."
        )

    lines.extend([
        "",
        "3. TEMPERATURAS (SALUD DEL EQUIPO)",
        "----------------------------------------------------------------------",
        (
            "* Procesador (CPU): máximo "
            f"{_fmt(stats, 'cpu_temp', 'max', ' °C')}; límite de referencia "
            f"{_param_fmt(hardware, 'CPU_TJUNCTION_LIMIT', ' °C')} "
            "(quedó por debajo por "
            f"{_margin_fmt(hardware, stats, 'CPU_TJUNCTION_LIMIT', 'cpu_temp', ' °C')})"
        ),
        (
            "* Tarjeta gráfica (GPU): "
            f"{_fmt(stats, 'gpu_temp', 'max', ' °C')} sensor principal y "
            f"{_fmt(stats, 'gpu_hotspot_temp', 'max', ' °C')} punto más caliente medido; "
            "referencias estimadas por HWiNFO: "
            f"{_param_fmt(hardware, 'GPU_EDGE_LIMIT', ' °C')} y "
            f"{_param_fmt(hardware, 'GPU_HOTSPOT_LIMIT', ' °C')} (quedaron por debajo "
            f"por {_margin_fmt(hardware, stats, 'GPU_EDGE_LIMIT', 'gpu_temp', ' °C')} "
            "y "
            f"{_margin_fmt(hardware, stats, 'GPU_HOTSPOT_LIMIT', 'gpu_hotspot_temp', ' °C')})"
        ),
        "* Las referencias térmicas son límites de comparación; las de GPU son estimaciones de HWiNFO.",
        "",
        "4. USO DE COMPONENTES Y MEMORIA",
        "----------------------------------------------------------------------",
        *component_usage_lines,
        (
            "* Memoria RAM: "
            f"{_format_used_capacity(stats, 'ram_used', ram_capacity)} usada en el pico"
            + (
                f"; quedan {(ram_cap - ram_used) / 1024.0:.1f} GB libres"
                if ram_cap is not None and ram_used is not None and ram_cap >= ram_used
                else ""
            )
        ),
        (
            "* Memoria gráfica (VRAM: memoria de la tarjeta gráfica): "
            + (
                f"en el 95 % de las lecturas se registraron {vram_p95 / 1024.0:.2f} GB "
                f"o menos ({100.0 * vram_p95 / vram_cap:.1f} % de capacidad). "
                if vram_p95 is not None and vram_cap is not None and vram_cap > 0
                else "uso registrado: NO DISPONIBLE. "
            )
            + (
                f"El pico fue {vram_used / 1024.0:.2f} de {vram_cap / 1024.0:.2f} GB; "
                if vram_used is not None and vram_cap is not None and vram_cap > 0
                else "pico: NO DISPONIBLE; "
            )
            + (
                f"quedó a 50 MB o menos del límite en {near_count[0]}/{near_count[1]} "
                f"lecturas ({100.0 * near_count[0] / near_count[1]:.2f} %)."
                if (near_count := _vram_near_limit_counts(stats, hardware)) is not None
                else "cercanía al límite: NO EVALUABLE."
            )
        ),
        "",
        "5. DIAGNÓSTICO Y QUÉ PUEDES PROBAR",
        "----------------------------------------------------------------------",
    ])

    if episode_summary is None:
        lines.append("* No hay datos suficientes para valorar los picos de tiempo de imagen.")
    elif episode_summary[0] == 0:
        lines.append("* No se registraron picos de tiempo de imagen por encima del umbral.")
    else:
        lines.append(
            "* Se registraron picos en las mediciones; estos datos no permiten "
            "determinar su causa ni confirmar que se notaran al jugar."
        )

    lines.extend(_player_diagnosis_lines(diagnostico))

    lines.extend([
        "",
        "QUÉ PROBAR",
        "----------------------------------------------------------------------",
    ])
    lines.extend(
        _recommendation_lines(recomendaciones, diagnostico.get("estado"))
    )
    lines.append(
        "* Para comparar otra captura, anota el juego, la resolución y los "
        "ajustes gráficos. Si notas una pausa, apunta también la hora aproximada."
    )
    lines.extend([
        "",
        "CÓMO SE HA MEDIDO",
        "----------------------------------------------------------------------",
        (
            "* Se cuenta un pico cuando varias mediciones seguidas de HWiNFO "
            "superan 0,1 s en el tiempo de imagen. Cada pico es un grupo de "
            "mediciones, no necesariamente una pausa que se notara al jugar."
        ),
        (
            "* En los picos destacados, al menos una medición superó 0,3 s. "
            "Ese corte solo separa las mediciones más largas de este informe; "
            "no es una escala universal de gravedad."
        ),
        (
            f"* La VRAM se considera cercana al límite cuando queda a "
            f"{MARGEN_CRITICO_MEMORIA_MB:g} MB o menos; el recuento usa lecturas válidas."
        ),
        (
            "* Proceso gráfico asociado a FPS/tiempo: "
            f"{_presentmon_process(data) or 'no identificado en el encabezado del CSV'}."
        ),
        (
            "* HWiNFO puede elegir automáticamente qué proceso gráfico seguir; "
            "si el nombre no aparece en el CSV, no se puede confirmar que esas "
            "lecturas pertenezcan al juego."
        ),
        "* La capacidad del resumen del equipo está redondeada; aquí se muestra el valor detectado con dos decimales.",
        "* Una lectura (muestra) es un registro del sensor, no un fotograma individual.",
        "",
        "GLOSARIO",
        "----------------------------------------------------------------------",
        "FPS: imágenes generadas por el juego por segundo; Hz: actualizaciones del monitor por segundo.",
        "ms: milésima de segundo (100 ms = 0,1 s).",
        "HWiNFO: programa que registró las lecturas de los sensores.",
        "",
        "======================================================================",
        "Proyecto realizado por Daniel Jaén y ChatGPT.",
    ])

    with open(output_path, "w", encoding="utf-8") as report_file:
        report_text = "\n".join(lines)
        filename_token = "__SOURCE_FILENAME_TOKEN__"
        if source_filename:
            report_text = report_text.replace(source_filename, filename_token)
        report_text = re.sub(r"(?<=\d)\.(?=\d)", ",", report_text)
        if source_filename:
            report_text = report_text.replace(filename_token, source_filename)
        report_file.write(report_text)


def _provenance_value(parameter):
    if not isinstance(parameter, dict):
        return "NO DISPONIBLE"

    value = parameter.get("value")
    unit = parameter.get("unit", parameter.get("unidad", ""))

    if value is None:
        return "NO RESUELTO"

    return f"{value} {unit}".rstrip()


def _provenance_parameter_lines(hardware):
    if not isinstance(hardware, dict):
        return ["* Parámetros: NO DISPONIBLES"]

    parameters = hardware.get("parametros", {})
    if not isinstance(parameters, dict) or not parameters:
        return ["* No hay parámetros registrados."]

    lines = []
    tiene_limites_gpu_estimados = False

    for name, parameter in parameters.items():
        if not isinstance(parameter, dict):
            continue

        status = parameter.get("status", "NO_DISPONIBLE")
        lines.append(f"* {name}: {_provenance_value(parameter)}")
        lines.append(f"  Estado: {status}")

        if status == "RESUELTO":
            limite_gpu_estimado = (
                name in ("GPU_EDGE_LIMIT", "GPU_HOTSPOT_LIMIT")
                and parameter.get("source_type") == "HWiNFO"
            )
            tiene_limites_gpu_estimados |= limite_gpu_estimado

            fields = (
                ("source", "Origen"),
                ("source_type", "Tipo de fuente"),
                ("derivation_method", "Método"),
                ("sample_count", "Muestras válidas"),
                ("estimate_mean", "Media de las estimaciones por muestra"),
                ("estimate_std", "Desviación estándar entre estimaciones"),
                ("source_sensors", "Sensores/datos de origen"),
            )
            for key, label in fields:
                value = parameter.get(key)
                if value is None:
                    continue
                if key == "derivation_method" and limite_gpu_estimado:
                    value = (
                        "Mediana de [temperatura por muestra / "
                        "(uso del límite térmico por muestra / 100)]"
                    )
                elif key == "sample_count" and limite_gpu_estimado:
                    label = "Pares de muestras válidos"
                elif key in ("estimate_mean", "estimate_std"):
                    unit = parameter.get("unit", parameter.get("unidad"))
                    if unit:
                        value = f"{value} {unit}"
                if isinstance(value, (list, tuple)):
                    value = ", ".join(map(str, value))
                lines.append(f"  {label}: {value}")

        elif status == "NO_RESUELTO":
            reason = parameter.get("motivo_no_resuelto")
            if reason:
                lines.append(f"  Motivo: {reason}")

        lines.append("")

    if tiene_limites_gpu_estimados:
        lines.extend([
            "* En los límites GPU estimados, la mediana de las "
            "estimaciones por muestra es el valor resuelto.",
            "  La media y la desviación estándar describen la dispersión "
            "de esas estimaciones; no son un intervalo de confianza ni "
            "un margen de error garantizado.",
            "",
        ])

    return lines or ["* No hay parámetros con información de procedencia."]


def generate_provenance_report(
    data,
    hardware,
    output_path,
    source_filename=None,
):
    captura = data.get("_captura", {}) if isinstance(data, dict) else {}
    if not isinstance(captura, dict):
        captura = {}

    source_name = (
        source_filename
        or captura.get("archivo")
        or "NO DISPONIBLE"
    )

    if isinstance(hardware, dict):
        identification = hardware.get("identificacion", {})
        parameters = hardware.get("parametros", {})
    else:
        identification = {}
        parameters = {}

    if not isinstance(identification, dict):
        identification = {}
    if not isinstance(parameters, dict):
        parameters = {}

    lines = [
        "======================================================================",
        "             ORIGEN Y TRAZABILIDAD DE LOS DATOS",
        "======================================================================",
        "",
        "1. INFORMACIÓN DE LA CAPTURA",
        "----------------------------------------------------------------------",
        f"* Archivo HWiNFO analizado: {source_name}",
        "* Fuente de telemetría de hardware: HWiNFO",
        "* Formato de entrada de hardware: CSV",
    ]

    collected_at = _format_inventory_timestamp(
        hardware.get("collected_at")
        if isinstance(hardware, dict)
        else None
    )
    if collected_at:
        lines.append(
            "* Recogida del inventario de hardware (hora local): "
            f"{collected_at}"
        )

    count_before_trim = captura.get("muestras_originales")
    count_analyzed = captura.get("muestras_analizadas")
    if count_before_trim is not None:
        if captura.get("inicio_captura") is not None:
            label = "Muestras con tiempo válido antes del recorte"
        else:
            label = "Muestras antes del recorte"
        lines.append(f"* {label}: {count_before_trim}")

    if count_analyzed is not None:
        lines.append(f"* Muestras del periodo analizado: {count_analyzed}")

    if (
        isinstance(count_before_trim, int)
        and isinstance(count_analyzed, int)
        and count_before_trim >= count_analyzed
    ):
        lines.append(
            "* Muestras excluidas por el recorte temporal: "
            f"{count_before_trim - count_analyzed}"
        )

    duration = captura.get("duracion_captura_seg")
    if duration is not None:
        lines.append(
            "* Duración entre la primera y la última marca temporal válida: "
            f"{_format_duration(duration)}"
        )

    if captura.get("activo"):
        lines.extend([
            (
                "* Recorte HWiNFO: "
                f"{captura.get('porcentaje_inicio', 0):g} % al inicio y "
                f"{captura.get('porcentaje_final', 0):g} % al final"
            ),
            (
                "* Duración del periodo HWiNFO analizado: "
                f"{_format_duration(captura.get('duracion_analizada_seg'))}"
            ),
            (
                "* Porcentaje HWiNFO analizado: "
                f"{captura.get('porcentaje_analizado', 100):g} %"
            ),
        ])
    else:
        lines.append("* Recorte HWiNFO aplicado: ninguno")

    lines.extend([
        "",
        "2. IDENTIFICACIÓN DEL HARDWARE",
        "----------------------------------------------------------------------",
    ])

    for component in ("cpu", "gpu"):
        detail = identification.get(component, {})
        if isinstance(detail, dict) and detail.get("name"):
            lines.append(f"* {component.upper()}: {detail['name']}")

    for key, label, default_unit in (
        ("RAM_CAPACITY", "RAM instalada", "MB"),
        ("VRAM_CAPACITY", "Capacidad de VRAM dedicada", "MB"),
        ("REFRESH_RATE", "Frecuencia de refresco", "Hz"),
    ):
        parameter = parameters.get(key, {})
        if not isinstance(parameter, dict):
            continue

        value = parameter.get("value")
        if value is not None:
            unit = parameter.get("unit", default_unit)
            lines.append(f"* {label}: {value} {unit}".rstrip())

    lines.extend([
        "",
        "3. ORIGEN Y RESOLUCIÓN DE LOS PARÁMETROS",
        "----------------------------------------------------------------------",
    ])
    lines.extend(_provenance_parameter_lines(hardware))

    lines.extend([
        "4. PARÁMETROS NO RESUELTOS AUTOMÁTICAMENTE",
        "----------------------------------------------------------------------",
        "* FPS_TARGET y FPS_LIMIT no se resuelven automáticamente.",
        (
            "* Los FPS observados no permiten determinar por sí solos "
            "un objetivo o límite configurado por el usuario."
        ),
        "",
        "5. PRINCIPIO DE TRAZABILIDAD",
        "----------------------------------------------------------------------",
        "* El analizador no sustituye información ausente por valores genéricos.",
        (
            "* Los parámetros derivados conservan su origen y método de "
            "resolución cuando esos datos están disponibles."
        ),
        "* La telemetría de hardware procede del archivo CSV de HWiNFO.",
        "",
        "======================================================================",
        "",
        "Proyecto realizado por Daniel Jaén y ChatGPT.",
    ])

    with open(output_path, "w", encoding="utf-8") as report_file:
        report_file.write("\n".join(lines))
