"""Exportación textual de resultados ya producidos por el análisis."""

from datetime import datetime
import math
import re

from localization import DEFAULT_LANGUAGE, normalize_language, tr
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


def _fmt(stats, key, field="avg", suffix="", language=DEFAULT_LANGUAGE):
    na = tr("label.not_available", language)
    value = stats.get(key, {}).get(field)
    if value is None:
        return na

    try:
        number = float(value)
        if not math.isfinite(number):
            return na
        return f"{number:.2f}{suffix}"
    except (TypeError, ValueError, OverflowError):
        return na


def _fmt_if_sampled(stats, key, field="avg", suffix="", language=DEFAULT_LANGUAGE):
    """Formatea un sensor solo si contiene muestras numéricas válidas."""
    na = tr("label.not_available", language)
    sensor = stats.get(key, {}) if isinstance(stats, dict) else {}
    if not isinstance(sensor, dict):
        return na

    samples = sensor.get("array")
    try:
        if samples is None or len(samples) == 0:
            return na
    except TypeError:
        return na

    return _fmt(stats, key, field, suffix, language=language)


def _format_duration(seconds, language=DEFAULT_LANGUAGE):
    na = tr("label.not_available", language)
    if seconds is None:
        return na

    try:
        number = float(seconds)
        if not math.isfinite(number):
            return na
        total = max(0, int(round(number)))
    except (TypeError, ValueError, OverflowError):
        return na

    hours, remainder = divmod(total, 3600)
    minutes, seconds_remainder = divmod(remainder, 60)

    if hours:
        return f"{hours} h {minutes:02d} min {seconds_remainder:02d} s"
    return f"{minutes} min {seconds_remainder:02d} s"


def _format_play_duration(seconds, language=DEFAULT_LANGUAGE):
    """Duración legible en horas/minutos, sin el detalle de segundos."""
    na = tr("label.not_available", language)
    try:
        total_minutes = max(0, int(float(seconds) // 60))
    except (TypeError, ValueError, OverflowError):
        return na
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


def _format_capacity_gb(value_mb, language=DEFAULT_LANGUAGE):
    value = _finite_number(value_mb)
    if value is None:
        return tr("label.not_available", language)
    value_gb = value / 1024.0
    nearest_integer = round(value_gb)
    if abs(value_gb - nearest_integer) < 0.05:
        return f"{nearest_integer} GB"
    formatted = f"{value_gb:.1f} GB"
    return formatted.replace(".", ",") if normalize_language(language) == "es" else formatted


def _format_used_capacity(stats, stat_key, capacity_mb, language=DEFAULT_LANGUAGE):
    used = _finite_number(stats.get(stat_key, {}).get("max"))
    capacity = _finite_number(capacity_mb)
    if used is None or capacity is None or capacity <= 0:
        return tr("label.not_available", language)
    percentage = 100.0 * used / capacity
    pct_suffix = " %" if normalize_language(language) == "es" else "%"
    formatted = (
        f"{used / 1024.0:.2f}/{capacity / 1024.0:.2f} GB "
        f"({percentage:.1f}{pct_suffix})"
    )
    return formatted.replace(".", ",") if normalize_language(language) == "es" else formatted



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


def _temperature_assessment(stats, hardware, language=DEFAULT_LANGUAGE):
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
        (tr("temp.cpu", language), cpu_max, cpu_limit),
        (tr("temp.gpu_edge", language), gpu_edge, edge_limit),
        (tr("temp.gpu_hotspot", language), gpu_hotspot, hotspot_limit),
    ):
        if temperature is None or limit is None:
            missing.append(label)
        else:
            margin = limit - temperature
            checks.append((label, margin > 0))
            margins.append(margin)

    reached = [label for label, below_limit in checks if not below_limit]
    if reached:
        return tr("temp.reached", language, reached=", ".join(reached))
    if missing and checks:
        return tr("temp.below_missing", language, missing=", ".join(missing))
    if missing:
        return tr("temp.insufficient", language)
    if margins:
        return tr("temp.below_all", language, margin=f"{min(margins):.1f}")
    return tr("temp.insufficient", language)


def _hardware_lines(hardware, language=DEFAULT_LANGUAGE):
    na_line = f"* {tr('label.hardware_context', language)}: {tr('label.not_available', language)}"
    if not isinstance(hardware, dict):
        return [na_line]

    identification = hardware.get("identificacion", {})
    parameters = hardware.get("parametros", {})
    if not isinstance(identification, dict):
        identification = {}
    if not isinstance(parameters, dict):
        parameters = {}

    lines = []
    gpu_label = tr("label.graphics_card", language)

    for component, label in (
        ("cpu", tr("label.processor", language)),
        ("gpu", gpu_label),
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
        lines.append(f"* {tr('label.ram', language)}: {_format_capacity_gb(ram_value, language)}")

    vram = parameters.get("VRAM_CAPACITY", {})
    vram_value = vram.get("value") if isinstance(vram, dict) else None
    if vram_value is not None:
        gpu_prefix = f"* {gpu_label}:"
        gpu_line_index = next(
            (index for index, line in enumerate(lines) if line.startswith(gpu_prefix)),
            None,
        )
        if gpu_line_index is not None:
            lines[gpu_line_index] += f" ({_format_capacity_gb(vram_value, language)} VRAM)"

    return lines or [na_line]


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


def _param_fmt(hardware, key, suffix="", decimals=1, language=DEFAULT_LANGUAGE):
    value = _param_value(hardware, key)
    if value is None:
        return tr("label.not_resolved", language)

    try:
        number = float(value)
        if not math.isfinite(number):
            return tr("label.not_available", language)
        return f"{number:.{decimals}f}{suffix}"
    except (TypeError, ValueError, OverflowError):
        return tr("label.not_available", language)


def _margin_fmt(
    hardware,
    stats,
    parameter_key,
    stat_key,
    suffix="",
    decimals=1,
    language=DEFAULT_LANGUAGE,
):
    na = tr("label.not_available", language)
    limit = _param_value(hardware, parameter_key)
    observed = stats.get(stat_key, {}).get("max")

    if limit is None or observed is None:
        return na

    try:
        margin = float(limit) - float(observed)
        if not math.isfinite(margin):
            return na
        return f"{margin:.{decimals}f}{suffix}"
    except (TypeError, ValueError, OverflowError):
        return na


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


def _recommendation_lines(recommendations, diagnosis_state=None, language=DEFAULT_LANGUAGE):
    if recommendations is None:
        return [tr("rec.unavailable", language)]

    if isinstance(recommendations, str):
        return [f"* {recommendations}"]

    if isinstance(recommendations, dict):
        if any(
            key in recommendations
            for key in ("texto", "recomendacion", "mensaje")
        ):
            recommendations = [recommendations]
        else:
            flattened = []
            for items in recommendations.values():
                if isinstance(items, (list, tuple)):
                    flattened.extend(items)
                elif items is not None:
                    flattened.append(items)
            recommendations = flattened

    if not isinstance(recommendations, (list, tuple)):
        return [tr("rec.unknown_format", language)]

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
        return [tr("rec.no_hw_change", language)]
    return [f"* {tr('sentence.no_specific_recommendation', language)}"]


def _player_diagnosis_lines(diagnostico, language=DEFAULT_LANGUAGE):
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
            tr(
                "diag.cpu_and_thread_detail",
                language,
                cpu=f"{cpu_pct:g}",
                thread=f"{thread_pct:g}",
            )
            if isinstance(cpu_pct, (int, float))
            and isinstance(thread_pct, (int, float))
            else ""
        )
        lines.append(tr("diag.cpu_and_thread", language, detail=detail))
    else:
        cpu_values = backed.get("ALTA_OCUPACION_CPU_OBSERVADA", {})
        cpu_pct = cpu_values.get("cpu_usage_p95") if isinstance(cpu_values, dict) else None
        if isinstance(cpu_pct, (int, float)):
            lines.append(tr("diag.cpu_high", language, cpu=f"{cpu_pct:g}"))
        thread_values = backed.get(
            "ALTA_OCUPACION_SUBPROCESO_CPU_OBSERVADA", {}
        )
        thread_pct = (
            thread_values.get("cpu_thread_usage_p95")
            if isinstance(thread_values, dict)
            else None
        )
        if isinstance(thread_pct, (int, float)):
            lines.append(tr("diag.thread_high", language, thread=f"{thread_pct:g}"))

    gpu_values = backed.get("ALTA_OCUPACION_GPU_OBSERVADA", {})
    gpu_pct = gpu_values.get("gpu_usage_p95") if isinstance(gpu_values, dict) else None
    if isinstance(gpu_pct, (int, float)):
        lines.append(tr("diag.gpu_high", language, gpu=f"{gpu_pct:g}"))

    if "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS" in backed:
        values = backed["CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS"]
        count = values.get("cpu_tjunction_prochot_coincident_samples")
        total = values.get("cpu_tjunction_prochot_valid_samples")
        detail = (
            tr("diag.samples_detail", language, count=f"{count:g}", total=f"{total:g}")
            if isinstance(count, (int, float)) and isinstance(total, (int, float))
            else ""
        )
        lines.append(tr("diag.cpu_tjunction_prochot", language, detail=detail))
    else:
        if "LIMITE_TERMICO_CPU_ALCANZADO" in backed:
            lines.append(tr("diag.cpu_thermal", language))
        if "INDICADOR_PROCHOT_CPU_OBSERVADO" in backed:
            lines.append(tr("diag.cpu_prochot", language))
    if "LIMITE_TERMICO_GPU_ALCANZADO" in backed:
        lines.append(tr("diag.gpu_thermal", language))

    if "PRESION_CAPACIDAD_VRAM" in backed:
        lines.append(tr("diag.vram_pressure", language))
    elif "PICO_VRAM_CERCANO_CAPACIDAD_OBSERVADO" in backed:
        lines.append(tr("diag.vram_peak", language))

    if "PRESION_CAPACIDAD_RAM" in backed:
        lines.append(tr("diag.ram_pressure", language))
    elif "PICO_RAM_CERCANO_CAPACIDAD_OBSERVADO" in backed:
        lines.append(tr("diag.ram_peak", language))
    if "MARGEN_COMPROMISO_MEMORIA_BAJO_OBSERVADO" in backed:
        lines.append(tr("diag.commit_low", language))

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
    language=DEFAULT_LANGUAGE,
):
    lang = normalize_language(language)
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
    temperature_status = _temperature_assessment(stats, hardware, language=lang)
    gpu_average = _finite_number(stats.get("gpu_usage", {}).get("avg"))
    episode_summary = _game_event_summary(eventos_temporales)
    temperature_status = _temperature_assessment(stats, hardware, language=lang)
    pct_suffix = " %" if lang == "es" else "%"
    component_usage_lines = [
        tr(
            "sec4.comp_load",
            lang,
            cpu=f"CPU {cpu_average:.1f}{pct_suffix}" if cpu_average is not None else tr("sec4.cpu_na", lang),
            gpu=f"GPU {gpu_average:.1f}{pct_suffix}." if gpu_average is not None else tr("sec4.gpu_na", lang),
        ),
        f"  {tr('sentence.cpu_gpu_averages_limit', lang)}",
    ]


    lines = [
        "======================================================================",
        f"         {tr('report.title', lang)}",
        "======================================================================",
        "",
        tr("report.quick_result", lang),
        "----------------------------------------------------------------------",
        tr("quick.temperatures", lang, status=temperature_status),
    ]
    if ram_used is not None and ram_cap is not None and ram_cap > 0:
        ram_pct = 100.0 * ram_used / ram_cap
        ram_free = max(0.0, ram_cap - ram_used) / 1024.0
        lines.append(
            tr("quick.ram", lang, pct=f"{ram_pct:.1f}", free=f"{ram_free:.1f}")
        )
    if episode_summary is None:
        lines.append(tr("quick.fluency_na", lang))
    elif episode_summary[0] == 0:
        lines.append(tr("quick.fluency_zero", lang))
    else:
        lines.append(tr("quick.fluency_count", lang, count=episode_summary[0]))
        lines.append(tr("quick.fluency_note", lang))
    lines.extend([
        "",
        tr("report.device", lang),
        "----------------------------------------------------------------------",
        *_hardware_lines(hardware, language=lang),
    ])
    if source_filename:
        lines.append(f"* {tr('label.analyzed_file', lang)}: {source_filename}")
    lines.append(tr("sec1.unrecorded", lang))
    refresh = _finite_number(refresh_rate)
    if refresh is not None:
        lines.append(tr("sec1.monitor", lang, hz=f"{refresh:g}"))
    lines.append(
        tr("sec1.analyzed_time", lang, duration=_format_play_duration(duration, language=lang))
    )

    lines.extend([
        "",
        tr("report.fluency", lang),
        "----------------------------------------------------------------------",
    ])
    if fps is not None:
        lines.append(tr("sec2.avg_fps", lang, fps=f"{fps:.1f}"))

    if episode_summary is None:
        lines.append(tr("sec2.peaks_na", lang))
    else:
        episode_count, severe_count = episode_summary
        lines.append(
            tr("sec2.peaks_summary", lang, count=episode_count, severe=severe_count)
        )
        if episode_count:
            lines.append(f"* {tr('sentence.not_perceived_confirmed', lang)}")
        else:
            lines.append(tr("sec2.peaks_none", lang))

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
            tr(
                "sec2.ft_quality",
                lang,
                valid=frame_time_quality["valid"],
                total=frame_time_quality["total"],
                invalid=frame_time_quality["invalid"],
            )
        )

    lines.extend([
        "",
        tr("report.temperatures", lang),
        "----------------------------------------------------------------------",
        tr(
            "sec3.cpu",
            lang,
            max_val=_fmt(stats, "cpu_temp", "max", " °C", language=lang),
            limit=_param_fmt(hardware, "CPU_TJUNCTION_LIMIT", " °C", language=lang),
            margin=_margin_fmt(hardware, stats, "CPU_TJUNCTION_LIMIT", "cpu_temp", " °C", language=lang),
        ),
        tr(
            "sec3.gpu",
            lang,
            edge=_fmt(stats, "gpu_temp", "max", " °C", language=lang),
            hotspot=_fmt(stats, "gpu_hotspot_temp", "max", " °C", language=lang),
            edge_limit=_param_fmt(hardware, "GPU_EDGE_LIMIT", " °C", language=lang),
            hotspot_limit=_param_fmt(hardware, "GPU_HOTSPOT_LIMIT", " °C", language=lang),
            edge_margin=_margin_fmt(hardware, stats, "GPU_EDGE_LIMIT", "gpu_temp", " °C", language=lang),
            hotspot_margin=_margin_fmt(hardware, stats, "GPU_HOTSPOT_LIMIT", "gpu_hotspot_temp", " °C", language=lang),
        ),
        tr("sec3.note", lang),
        "",
        tr("report.components_memory", lang),
        "----------------------------------------------------------------------",
        *component_usage_lines,
        (
            tr(
                "sec4.ram_peak",
                lang,
                used=_format_used_capacity(stats, "ram_used", ram_capacity, language=lang),
            )
            + (
                tr("sec4.ram_free_suffix", lang, free=f"{(ram_cap - ram_used) / 1024.0:.1f}")
                if ram_cap is not None and ram_used is not None and ram_cap >= ram_used
                else ""
            )
        ),
        (
            tr("sec4.vram_prefix", lang)
            + (
                tr(
                    "sec4.vram_p95",
                    lang,
                    p95=f"{vram_p95 / 1024.0:.2f}",
                    pct=f"{100.0 * vram_p95 / vram_cap:.1f}",
                )
                if vram_p95 is not None and vram_cap is not None and vram_cap > 0
                else tr("sec4.vram_p95_na", lang)
            )
            + (
                tr(
                    "sec4.vram_peak",
                    lang,
                    used=f"{vram_used / 1024.0:.2f}",
                    cap=f"{vram_cap / 1024.0:.2f}",
                )
                if vram_used is not None and vram_cap is not None and vram_cap > 0
                else tr("sec4.vram_peak_na", lang)
            )
            + (
                tr(
                    "sec4.vram_near",
                    lang,
                    near=near_count[0],
                    total=near_count[1],
                    pct=f"{100.0 * near_count[0] / near_count[1]:.2f}",
                )
                if (near_count := _vram_near_limit_counts(stats, hardware)) is not None
                else tr("sec4.vram_near_na", lang)
            )
        ),
        "",
        tr("report.diagnosis", lang),
        "----------------------------------------------------------------------",
    ])

    if episode_summary is None:
        lines.append(tr("sec5.ep_na", lang))
    elif episode_summary[0] == 0:
        lines.append(tr("sec5.ep_zero", lang))
    else:
        lines.append(tr("sec5.ep_some", lang))

    lines.extend(_player_diagnosis_lines(diagnostico, language=lang))

    lines.extend([
        "",
        tr("report.what_to_try", lang),
        "----------------------------------------------------------------------",
    ])
    lines.extend(
        _recommendation_lines(recomendaciones, diagnostico.get("estado"), language=lang)
    )
    lines.append(tr("rec.compare_tip", lang))
    lines.extend([
        "",
        tr("report.measurement", lang),
        "----------------------------------------------------------------------",
        tr("meas.peak_def", lang),
        tr("meas.severe_def", lang),
        tr("meas.vram_margin", lang, margin=f"{MARGEN_CRITICO_MEMORIA_MB:g}"),
        tr(
            "meas.process",
            lang,
            process=_presentmon_process(data) or tr("meas.process_unknown", lang),
        ),
        tr("meas.process_note", lang),
        tr("meas.rounding_note", lang),
        tr("meas.sample_note", lang),
        "",
        tr("report.glossary", lang),
        "----------------------------------------------------------------------",
        tr("gloss.fps", lang),
        tr("gloss.ms", lang),
        tr("gloss.hwinfo", lang),
        "",
        "======================================================================",
        tr("report.footer", lang),
    ])

    with open(output_path, "w", encoding="utf-8") as report_file:
        report_text = "\n".join(lines)
        if lang == "es":
            filename_token = "__SOURCE_FILENAME_TOKEN__"
            if source_filename:
                report_text = report_text.replace(source_filename, filename_token)
            report_text = re.sub(r"(?<=\d)\.(?=\d)", ",", report_text)
            if source_filename:
                report_text = report_text.replace(filename_token, source_filename)
        report_file.write(report_text)


def _provenance_value(parameter, language=DEFAULT_LANGUAGE):
    if not isinstance(parameter, dict):
        return tr("label.not_available", language)

    value = parameter.get("value")
    unit = parameter.get("unit", parameter.get("unidad", ""))

    if value is None:
        return tr("label.not_resolved", language)

    return f"{value} {unit}".rstrip()


def _provenance_parameter_lines(hardware, language=DEFAULT_LANGUAGE):
    if not isinstance(hardware, dict):
        return [tr("prov.params_na", language)]

    parameters = hardware.get("parametros", {})
    if not isinstance(parameters, dict) or not parameters:
        return [tr("prov.params_empty", language)]

    lines = []
    tiene_limites_gpu_estimados = False

    for name, parameter in parameters.items():
        if not isinstance(parameter, dict):
            continue

        status = parameter.get("status", "NO_DISPONIBLE")
        translated_status = tr(f"prov.status.{status}", language)
        if translated_status == f"prov.status.{status}":
            translated_status = status
        lines.append(f"* {name}: {_provenance_value(parameter, language=language)}")
        lines.append(tr("prov.param_status", language, status=translated_status))

        if status == "RESUELTO":
            limite_gpu_estimado = (
                name in ("GPU_EDGE_LIMIT", "GPU_HOTSPOT_LIMIT")
                and parameter.get("source_type") == "HWiNFO"
            )
            tiene_limites_gpu_estimados |= limite_gpu_estimado

            fields = (
                ("source", tr("prov.field.source", language)),
                ("source_type", tr("prov.field.source_type", language)),
                ("derivation_method", tr("prov.field.derivation_method", language)),
                ("sample_count", tr("prov.field.sample_count", language)),
                ("estimate_mean", tr("prov.field.estimate_mean", language)),
                ("estimate_std", tr("prov.field.estimate_std", language)),
                ("source_sensors", tr("prov.field.source_sensors", language)),
            )
            for key, label in fields:
                value = parameter.get(key)
                if value is None:
                    continue
                if key == "source" and limite_gpu_estimado:
                    source_key = (
                        "prov.gpu_edge_source"
                        if name == "GPU_EDGE_LIMIT"
                        else "prov.gpu_hotspot_source"
                    )
                    value = tr(source_key, language)
                elif key == "source_type" and isinstance(value, str):
                    translated_type = tr(f"prov.source_type.{value}", language)
                    if translated_type != f"prov.source_type.{value}":
                        value = translated_type
                elif key == "derivation_method" and limite_gpu_estimado:
                    value = tr("prov.gpu_limit_method", language)
                elif key == "sample_count" and limite_gpu_estimado:
                    label = tr("prov.field.sample_pairs", language)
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
                lines.append(tr("prov.unresolved_reason", language, reason=reason))

        lines.append("")

    if tiene_limites_gpu_estimados:
        lines.extend([
            tr("prov.gpu_limit_note1", language),
            tr("prov.gpu_limit_note2", language),
            "",
        ])

    return lines or [tr("prov.params_no_prov", language)]

def generate_provenance_report(
    data,
    hardware,
    output_path,
    source_filename=None,
    language=DEFAULT_LANGUAGE,
):
    lang = normalize_language(language)
    captura = data.get("_captura", {}) if isinstance(data, dict) else {}
    if not isinstance(captura, dict):
        captura = {}

    source_name = (
        source_filename
        or captura.get("archivo")
        or tr("label.not_available", lang)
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
        f"             {tr('report.provenance_title', lang)}",
        "======================================================================",
        "",
        tr("prov.sec1", lang),
        "----------------------------------------------------------------------",
        tr("prov.file", lang, name=source_name),
        tr("prov.source", lang),
        tr("prov.format", lang),
    ]

    collected_at = _format_inventory_timestamp(
        hardware.get("collected_at")
        if isinstance(hardware, dict)
        else None
    )
    if collected_at:
        lines.append(tr("prov.collected_at", lang, ts=collected_at))

    count_before_trim = captura.get("muestras_originales")
    count_analyzed = captura.get("muestras_analizadas")
    if count_before_trim is not None:
        if captura.get("inicio_captura") is not None:
            label = tr("prov.samples_valid_before", lang)
        else:
            label = tr("prov.samples_before", lang)
        lines.append(f"* {label}: {count_before_trim}")

    if count_analyzed is not None:
        lines.append(tr("prov.samples_analyzed", lang, count=count_analyzed))

    if (
        isinstance(count_before_trim, int)
        and isinstance(count_analyzed, int)
        and count_before_trim >= count_analyzed
    ):
        lines.append(
            tr("prov.samples_excluded", lang, count=count_before_trim - count_analyzed)
        )

    duration = captura.get("duracion_captura_seg")
    if duration is not None:
        lines.append(
            tr(
                "prov.duration_total",
                lang,
                duration=_format_duration(duration, language=lang),
            )
        )

    if captura.get("activo"):
        lines.extend([
            tr(
                "prov.trim_active",
                lang,
                start=f"{captura.get('porcentaje_inicio', 0):g}",
                end=f"{captura.get('porcentaje_final', 0):g}",
            ),
            tr(
                "prov.trim_duration",
                lang,
                duration=_format_duration(captura.get("duracion_analizada_seg"), language=lang),
            ),
            tr(
                "prov.trim_pct",
                lang,
                pct=f"{captura.get('porcentaje_analizado', 100):g}",
            ),
        ])
    else:
        lines.append(tr("prov.trim_none", lang))

    lines.extend([
        "",
        tr("prov.sec2", lang),
        "----------------------------------------------------------------------",
    ])

    for component in ("cpu", "gpu"):
        detail = identification.get(component, {})
        if isinstance(detail, dict) and detail.get("name"):
            lines.append(f"* {component.upper()}: {detail['name']}")

    for key, label_key, default_unit in (
        ("RAM_CAPACITY", "prov.ram_installed", "MB"),
        ("VRAM_CAPACITY", "prov.vram_dedicated", "MB"),
        ("REFRESH_RATE", "prov.refresh_rate", "Hz"),
    ):
        parameter = parameters.get(key, {})
        if not isinstance(parameter, dict):
            continue

        value = parameter.get("value")
        if value is not None:
            unit = parameter.get("unit", default_unit)
            lines.append(f"* {tr(label_key, lang)}: {value} {unit}".rstrip())

    lines.extend([
        "",
        tr("prov.sec3", lang),
        "----------------------------------------------------------------------",
    ])
    lines.extend(_provenance_parameter_lines(hardware, language=lang))

    lines.extend([
        tr("prov.sec4", lang),
        "----------------------------------------------------------------------",
        tr("prov.fps_unresolved", lang),
        tr("prov.fps_unresolved_note", lang),
        "",
        tr("prov.sec5", lang),
        "----------------------------------------------------------------------",
        tr("prov.principle1", lang),
        tr("prov.principle2", lang),
        tr("prov.principle3", lang),
        "",
        "======================================================================",
        "",
        tr("report.footer", lang),
    ])

    with open(output_path, "w", encoding="utf-8") as report_file:
        report_file.write("\n".join(lines))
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
    return ["* Sin problemas relevantes detectados."]
