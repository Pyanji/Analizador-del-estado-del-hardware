import numpy as np


def _base_results(status="NO_EVALUABLE", reason="DATOS_INSUFICIENTES"):
    return {
        "fps_avg": None,
        "fps_1percent_low": None,
        "fps_01percent_low": None,
        "total_frames": 0,
        "frames_excluidos_carga": 0,
        "frames_tiempo_desconocido": 0,
        "duracion_excluida_carga_sec": 0.0,
        "frames_low_1percent": 0,
        "frames_low_01percent": 0,
        "indice_relativo_bajos_pct": None,
        "indice_status": status,
        "motivo": reason,
        "metodo_low": "MEDIA_DE_FRAMES_LENTOS_POR_TIEMPO_ACUMULADO",
    }


def _low_average_fps(frame_times_ms, fraction):
    """
    Calcula FPS como la inversa del frametime medio de los frames más lentos
    que acumulan la fracción indicada del tiempo total.
    """
    total_time_ms = float(np.sum(frame_times_ms))
    target_time_ms = total_time_ms * fraction

    slowest_first = np.sort(frame_times_ms)[::-1]
    cumulative_time_ms = np.cumsum(slowest_first)

    selected_count = int(
        np.searchsorted(cumulative_time_ms, target_time_ms, side="left") + 1
    )
    selected_count = min(selected_count, len(slowest_first))

    selected_mean_ms = float(np.mean(slowest_first[:selected_count]))
    if not np.isfinite(selected_mean_ms) or selected_mean_ms <= 0:
        return None, 0

    return 1000.0 / selected_mean_ms, selected_count


def calculate_fluency_metrics(
    frame_times_series,
    elapsed_time_sec=None,
    load_intervals=None,
):
    """
    Calcula FPS medio, 1% Low, 0.1% Low e índice relativo de FPS bajos.

    Parámetros:
      frame_times_series:
          Frametime de cada frame en milisegundos.
      elapsed_time_sec:
          Tiempo transcurrido desde el inicio de CapFrameX, alineado muestra
          a muestra con frame_times_series.
      load_intervals:
          Secuencia de pares (inicio_seg, fin_seg), con fin exclusivo,
          relativos al mismo inicio de captura. Una lista vacía significa que
          las anotaciones se revisaron y no hay intervalos de carga.
          None significa que no se proporcionaron anotaciones; en ese caso no
          se calcula el índice de juego activo.

    Las muestras dentro de intervalos de carga se excluyen del cálculo.
    Las muestras válidas sin timestamp se excluyen si hay intervalos de carga,
    porque no se puede determinar si coinciden con uno.
    """
    result = _base_results()

    if load_intervals is None:
        result["motivo"] = "ANOTACIONES_DE_CARGA_AUSENTES"
        return result

    try:
        frame_times = np.asarray(frame_times_series, dtype=float).reshape(-1)
    except (TypeError, ValueError, OverflowError):
        result["motivo"] = "FRAME_TIMES_INVALIDOS"
        return result

    if frame_times.size == 0:
        return result

    valid_frame_time = np.isfinite(frame_times) & (frame_times > 0)
    keep = valid_frame_time.copy()

    try:
        intervals = list(load_intervals)
    except TypeError:
        result["motivo"] = "INTERVALOS_DE_CARGA_INVALIDOS"
        return result

    validated_intervals = []
    for interval in intervals:
        if not isinstance(interval, (list, tuple)) or len(interval) != 2:
            result["motivo"] = "INTERVALOS_DE_CARGA_INVALIDOS"
            return result

        try:
            start_sec = float(interval[0])
            end_sec = float(interval[1])
        except (TypeError, ValueError, OverflowError):
            result["motivo"] = "INTERVALOS_DE_CARGA_INVALIDOS"
            return result

        if (
            not np.isfinite(start_sec)
            or not np.isfinite(end_sec)
            or end_sec <= start_sec
        ):
            result["motivo"] = "INTERVALOS_DE_CARGA_INVALIDOS"
            return result

        validated_intervals.append((start_sec, end_sec))

    frames_excluded_load = 0
    frames_unknown_time = 0
    excluded_load_duration_ms = 0.0

    if validated_intervals:
        if elapsed_time_sec is None:
            result["motivo"] = "EJE_TEMPORAL_AUSENTE"
            return result

        try:
            elapsed = np.asarray(elapsed_time_sec, dtype=float).reshape(-1)
        except (TypeError, ValueError, OverflowError):
            result["motivo"] = "EJE_TEMPORAL_INVALIDO"
            return result

        if elapsed.size != frame_times.size:
            result["motivo"] = "LONGITUDES_NO_ALINEADAS"
            return result

        valid_elapsed = np.isfinite(elapsed)
        in_load_interval = np.zeros(frame_times.size, dtype=bool)

        for start_sec, end_sec in validated_intervals:
            in_load_interval |= (
                valid_elapsed
                & (elapsed >= start_sec)
                & (elapsed < end_sec)
            )

        frames_excluded_load = int(
            np.count_nonzero(valid_frame_time & in_load_interval)
        )
        excluded_load_duration_ms = float(
            np.sum(frame_times[valid_frame_time & in_load_interval])
        )

        unknown_time = valid_frame_time & ~valid_elapsed
        frames_unknown_time = int(np.count_nonzero(unknown_time))

        # Sin tiempo no se puede verificar si la muestra coincide con una carga.
        keep &= valid_elapsed & ~in_load_interval

    selected_frame_times = frame_times[keep]

    result.update({
        "frames_excluidos_carga": frames_excluded_load,
        "frames_tiempo_desconocido": frames_unknown_time,
        "duracion_excluida_carga_sec": excluded_load_duration_ms / 1000.0,
        "total_frames": int(selected_frame_times.size),
    })

    if selected_frame_times.size == 0:
        result["motivo"] = "SIN_FRAMES_VALIDOS_TRAS_EL_FILTRO"
        return result

    total_time_ms = float(np.sum(selected_frame_times))
    if not np.isfinite(total_time_ms) or total_time_ms <= 0:
        result["motivo"] = "DURACION_TOTAL_INVALIDA"
        return result

    fps_avg = selected_frame_times.size * 1000.0 / total_time_ms
    fps_1percent_low, frames_low_1percent = _low_average_fps(
        selected_frame_times,
        0.01,
    )
    fps_01percent_low, frames_low_01percent = _low_average_fps(
        selected_frame_times,
        0.001,
    )

    calculated_values = (fps_avg, fps_1percent_low, fps_01percent_low)
    if any(
        value is None or not np.isfinite(value) or value <= 0
        for value in calculated_values
    ):
        result["motivo"] = "METRICAS_NO_FINITAS"
        return result

    indice_pct = 100.0 * fps_1percent_low / fps_avg

    # No se recorta el resultado silenciosamente. Un 1% Low superior al
    # promedio indica que hay que revisar la consistencia de las métricas.
    if indice_pct > 100.0 + 1e-9:
        indice_pct_result = None
        indice_status = "INCONSISTENCIA_METRICAS"
        reason = "1_PERCENT_LOW_SUPERA_FPS_MEDIO"
    else:
        indice_pct_result = round(indice_pct, 2)
        indice_status = "EVALUADO"
        reason = None

    result.update({
        "fps_avg": round(float(fps_avg), 2),
        "fps_1percent_low": round(float(fps_1percent_low), 2),
        "fps_01percent_low": round(float(fps_01percent_low), 2),
        "frames_low_1percent": int(frames_low_1percent),
        "frames_low_01percent": int(frames_low_01percent),
        "indice_relativo_bajos_pct": indice_pct_result,
        "indice_status": indice_status,
        "motivo": reason,
    })

    return result