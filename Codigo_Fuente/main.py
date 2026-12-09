import argparse
import json
import subprocess
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import cargar_y_resolver_hardware
from loaders.csv_loader import load_telemetry
from localization import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    normalize_language,
    tr,
)
from metrics.statistics import calcular_estadisticas
from metrics.workload import determinar_workload
from metrics.evidence import extraer_evidencias
from metrics.hypothesis import generar_hipotesis
from metrics.evaluation import (
    detectar_reglas_no_evaluables_por_cobertura,
    evaluar_hipotesis,
)
from metrics.diagnosis import generar_diagnostico
from metrics.recomendations import generar_recomendaciones
from metrics.temporal import detectar_eventos_temporales
from metrics.r0011 import clasificar_r0011

from exporters.text_exporter import (
    generate_text_report,
    generate_provenance_report,
)


INTERVALO_ACTUALIZACION_HARDWARE = timedelta(days=30)


def _fecha_recogida_hardware(hardware_path):
    """Lee la fecha UTC de recogida del inventario, si está disponible."""
    try:
        with open(hardware_path, "r", encoding="utf-8-sig") as file:
            raw = json.load(file)
        timestamp = raw.get("collected_at") if isinstance(raw, dict) else None
        if not isinstance(timestamp, str) or not timestamp.strip():
            return None
        parsed = datetime.fromisoformat(timestamp.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return None


def _actualizar_inventario_si_antiguo(project_root, hardware_path):
    """Actualiza el inventario vencido y conserva el anterior si falla."""
    collected_at = _fecha_recogida_hardware(hardware_path)
    now = datetime.now(timezone.utc)

    if (
        collected_at is not None
        and now - collected_at < INTERVALO_ACTUALIZACION_HARDWARE
    ):
        age_days = max(0, (now - collected_at).days)
        print(
            "[*] Inventario de hardware actualizado hace "
            f"{age_days} día(s); no requiere renovación."
        )
        return

    if not hardware_path.exists():
        print(
            "[*] No existe un inventario de hardware; "
            "se realizará la primera recogida."
        )
    elif collected_at is None:
        print(
            "[*] El inventario de hardware no tiene una fecha de recogida "
            "válida; se intentará actualizar."
        )
    else:
        print(
            "[*] El inventario de hardware tiene 30 días o más; "
            "se intentará actualizar."
        )

    collector = project_root / "tools" / "Obtener_hardware.ps1"
    if not collector.is_file():
        print(
            "[!] No se encontró tools/Obtener_hardware.ps1; "
            "se usará el inventario existente."
        )
        return

    try:
        previous_content = hardware_path.read_bytes() if hardware_path.exists() else None
    except OSError as error:
        print(
            f"[!] No se pudo proteger el inventario actual: {error}. "
            "Se omitirá la actualización."
        )
        return

    try:
        completed = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(collector),
            ],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        refreshed_at = _fecha_recogida_hardware(hardware_path)
        try:
            with open(hardware_path, "r", encoding="utf-8-sig") as file:
                refreshed_raw = json.load(file)
            refreshed_data = refreshed_raw.get("data", {})
            missing_core_sections = [
                section
                for section in ("cpu", "gpu", "memory")
                if not isinstance(refreshed_data.get(section), list)
                or not refreshed_data[section]
            ]
        except (OSError, json.JSONDecodeError, AttributeError):
            missing_core_sections = ["JSON válido"]

        unchanged_timestamp = (
            collected_at is not None
            and refreshed_at is not None
            and refreshed_at <= collected_at
        )
        invalid_core_data = bool(missing_core_sections)
        if (
            completed.returncode != 0
            or refreshed_at is None
            or unchanged_timestamp
            or invalid_core_data
        ):
            if previous_content is not None:
                hardware_path.write_bytes(previous_content)
            details = (completed.stderr or completed.stdout or "sin detalles").strip()
            if completed.returncode != 0:
                print(
                    f"[!] El recolector terminó con código "
                    f"{completed.returncode}: {details}"
                )
            else:
                if invalid_core_data:
                    missing = ", ".join(missing_core_sections)
                    print(
                        "[!] El inventario nuevo no contiene datos válidos "
                        f"de {missing}; se restaura el anterior."
                    )
                else:
                    print(
                        "[!] El recolector no generó un inventario nuevo "
                        "y válido; se restaura el anterior."
                    )
            print("[*] El análisis continuará con el inventario anterior.")
            return

        print("[+] Inventario de hardware actualizado correctamente.")
        if completed.stdout.strip():
            print(completed.stdout.strip())
    except (OSError, subprocess.TimeoutExpired) as error:
        if previous_content is not None:
            try:
                hardware_path.write_bytes(previous_content)
            except OSError as restore_error:
                print(f"[!] No se pudo restaurar el inventario anterior: {restore_error}")
        print(
            f"[!] No se pudo actualizar el inventario ({error}); "
            "se continuará con el inventario anterior."
        )


def cargar_hardware(telemetry=None):
    """Obtiene el contexto de hardware y los parámetros para el análisis."""
    project_root = Path(__file__).resolve().parent
    hardware_path = project_root / "tools" / "Hardware_Raw.json"
    _actualizar_inventario_si_antiguo(project_root, hardware_path)
    return cargar_y_resolver_hardware(hardware_path, telemetry)


def analyze_file(file_path: Path, language: str = DEFAULT_LANGUAGE):
    """Analiza una captura HWiNFO y produce los resultados del análisis."""
    lang = normalize_language(language)
    data = load_telemetry(file_path)
    hardware = cargar_hardware(data)
    stats = calcular_estadisticas(data)

    eventos_temporales = detectar_eventos_temporales(
        data.get("_temporal_completa", {}),
        data.get("_captura", {}),
    )
    clasificaciones_r0011 = clasificar_r0011(
        eventos_temporales,
        data.get("_temporal_completa", {}),
    )

    workload = determinar_workload(data, stats)
    parametros = hardware.get("parametros", {})

    evidencias = extraer_evidencias(
        data,
        stats,
        workload,
        parametros,
    )
    hipotesis = generar_hipotesis(evidencias, parametros)
    evaluacion = evaluar_hipotesis(
        hipotesis,
        evidencias,
        workload,
        parametros,
    )
    reglas_no_evaluables_cobertura = (
        detectar_reglas_no_evaluables_por_cobertura(
            evidencias,
            hipotesis,
        )
    )
    diagnostico = generar_diagnostico(
        evaluacion,
        reglas_no_evaluables_cobertura,
    )
    recomendaciones = generar_recomendaciones(diagnostico, language=lang)

    return {
        "hardware": hardware,
        "data": data,
        "stats": stats,
        "eventos_temporales": eventos_temporales,
        "clasificaciones_r0011": clasificaciones_r0011,
        "workload": workload,
        "evidencias": evidencias,
        "hipotesis": hipotesis,
        "evaluacion": evaluacion,
        "reglas_no_evaluables_cobertura": reglas_no_evaluables_cobertura,
        "diagnostico": diagnostico,
        "recomendaciones": recomendaciones,
    }


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="main.py",
        add_help=True,
    )
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGUAGES,
        default=DEFAULT_LANGUAGE,
        help="Report language: es (default) or en.",
    )
    parser.add_argument(
        "csv_files",
        nargs="*",
        help="Path(s) to HWiNFO CSV file(s).",
    )
    return parser.parse_args(argv)


def main():
    args = _parse_args(sys.argv[1:])
    lang = normalize_language(args.lang)

    if not args.csv_files:
        print(tr("cli.usage", lang))
        try:
            input(tr("cli.press_enter", lang))
        except (EOFError, KeyboardInterrupt):
            pass
        return

    for raw_path in args.csv_files:
        file_path = Path(raw_path)

        try:
            print(tr("cli.analyzing", lang, name=file_path.name))
            resultado = analyze_file(file_path, language=lang)

            hardware = resultado["hardware"]

            print(
                tr(
                    "cli.hardware_status",
                    lang,
                    status=hardware.get("estado", tr("label.not_available", lang)),
                )
            )

            for nombre, parametro in hardware.get(
                "parametros",
                {},
            ).items():
                valor = parametro.get("value")
                unidad = parametro.get("unit", "")
                valor_mostrado = (
                    valor if valor is not None else tr("label.not_available", lang)
                )

                print(
                    f"    {nombre}: "
                    f"{parametro.get('status', 'NO_DISPONIBLE')} -> "
                    f"{valor_mostrado} {unidad}"
                )

            output_txt = (
                file_path.parent
                / f"{tr('file.summary_prefix', lang)}{file_path.stem}.txt"
            )
            output_origen = (
                file_path.parent
                / f"{tr('file.provenance_prefix', lang)}{file_path.stem}.txt"
            )

            generate_text_report(
                resultado["data"],
                resultado["stats"],
                resultado["diagnostico"],
                output_txt,
                hardware=resultado["hardware"],
                workload=resultado["workload"],
                eventos_temporales=resultado["eventos_temporales"],
                clasificaciones_r0011=resultado["clasificaciones_r0011"],
                recomendaciones=resultado["recomendaciones"],
                source_filename=file_path.name,
                language=lang,
            )

            generate_provenance_report(
                resultado["data"],
                resultado["hardware"],
                output_origen,
                source_filename=file_path.name,
                language=lang,
            )

            print(tr("cli.report_written", lang, path=output_txt))
            print(tr("cli.provenance_written", lang, path=output_origen))
            print(tr("cli.completed", lang))

        except Exception as error:
            print(tr("cli.error", lang, error=error))
            traceback.print_exc()

    try:
        input(tr("cli.press_enter", lang))
    except (EOFError, KeyboardInterrupt):
        pass

if __name__ == "__main__":
    main()
