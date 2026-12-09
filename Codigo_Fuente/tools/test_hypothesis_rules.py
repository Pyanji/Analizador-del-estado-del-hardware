"""Comprobaciones sintéticas de generación, evaluación y recomendación.

Ejecutar desde la raíz del proyecto con:
    py -m unittest tools.test_hypothesis_rules -v

No lee ni modifica capturas reales.
"""

import unittest

from metrics.diagnosis import generar_diagnostico
from metrics.evaluation import (
    detectar_reglas_no_evaluables_por_cobertura,
    evaluar_hipotesis,
)
from metrics.evidence import extraer_evidencias
from metrics.hypothesis import generar_hipotesis
from metrics.recomendations import generar_recomendaciones
from metrics.statistics import calcular_estadisticas
from exporters.text_exporter import _diagnosis_lines


def evidencia(evidence_id, value, unit=""):
    return {
        "id": evidence_id,
        "tipo": "SINTETICA",
        "contenido": {"valor": value, "unidad": unit},
        "origen": ["synthetic-test"],
        "contexto": {},
    }


def evidencia_con_cobertura(evidence_id, value, valid, total):
    return {
        "id": evidence_id,
        "tipo": "SINTETICA",
        "contenido": {"valor": value, "unidad": "%"},
        "origen": [f"statistics.synthetic.{evidence_id}"],
        "contexto": {
            "muestras_validas": valid,
            "muestras_totales": total,
            "cobertura_pct": 100 * valid / total,
        },
    }


class HypothesisRulesTests(unittest.TestCase):
    def evaluar(self, evidences, parameters=None):
        hypotheses = generar_hipotesis(evidences, parameters or {})
        evaluations = evaluar_hipotesis(hypotheses, evidences)
        diagnosis = generar_diagnostico(evaluations)
        return hypotheses, evaluations, diagnosis

    def test_incomplete_coverage_is_reported_without_forming_hypothesis(self):
        evidences = {
            "E-CPU-USAGE-P95": evidencia_con_cobertura(
                "E-CPU-USAGE-P95", 90, 30, 100
            )
        }
        hypotheses = generar_hipotesis(evidences, {})
        no_evaluables = detectar_reglas_no_evaluables_por_cobertura(
            evidences, hypotheses
        )
        self.assertFalse(hypotheses)
        self.assertEqual(len(no_evaluables), 1)
        self.assertEqual(no_evaluables[0]["id_regla"], "ER-0004")
        self.assertEqual(
            no_evaluables[0]["rutas_incompletas"][0][0]["cobertura_pct"],
            30.0,
        )

    def test_complete_coverage_is_not_reported_as_incomplete(self):
        evidences = {
            "E-CPU-USAGE-P95": evidencia_con_cobertura(
                "E-CPU-USAGE-P95", 90, 100, 100
            )
        }
        self.assertEqual(
            detectar_reglas_no_evaluables_por_cobertura(evidences, {}), []
        )

    def test_parameter_evidence_is_not_counted_as_a_telemetry_series(self):
        evidences = {
            "E-VRAM-USED-P95": evidencia_con_cobertura(
                "E-VRAM-USED-P95", 7000, 30, 100
            ),
            "E-VRAM-CAPACITY": evidencia(
                "E-VRAM-CAPACITY", 8000, "MB"
            ),
        }
        no_evaluables = detectar_reglas_no_evaluables_por_cobertura(
            evidences, {}
        )
        self.assertEqual(len(no_evaluables), 1)
        ids_reportados = {
            detalle["evidencia"]
            for ruta in no_evaluables[0]["rutas_incompletas"]
            for detalle in ruta
        }
        self.assertEqual(ids_reportados, {"E-VRAM-USED-P95"})

    def test_complete_gpu_thermal_alternative_satisfies_coverage(self):
        evidences = {
            "E-GPU-EDGE-TEMP-MAX": evidencia_con_cobertura(
                "E-GPU-EDGE-TEMP-MAX", 90, 30, 100
            ),
            "E-GPU-EDGE-LIMIT": evidencia("E-GPU-EDGE-LIMIT", 100, "°C"),
            "E-GPU-HOTSPOT-TEMP-MAX": evidencia_con_cobertura(
                "E-GPU-HOTSPOT-TEMP-MAX", 80, 100, 100
            ),
            "E-GPU-HOTSPOT-LIMIT": evidencia(
                "E-GPU-HOTSPOT-LIMIT", 110, "°C"
            ),
        }
        self.assertEqual(
            detectar_reglas_no_evaluables_por_cobertura(evidences, {}), []
        )

    def test_vram_capacity_generates_diagnosis_and_recommendation(self):
        params = {"VRAM_CAPACITY": {"status": "RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-MAX": evidencia("E-VRAM-USED-MAX", 7970, "MB"),
            "E-VRAM-USED-P95": evidencia("E-VRAM-USED-P95", 7970, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
        }
        hypotheses, evaluations, diagnosis = self.evaluar(evidences, params)
        self.assertIn("PRESION_CAPACIDAD_VRAM", [h["tipo"] for h in hypotheses.values()])
        self.assertIn("RESPALDADA", [e["estado"] for e in evaluations.values()])
        self.assertTrue(generar_recomendaciones(diagnosis)["vram"])

    def test_vram_recommendation_compares_frame_time_episodes(self):
        params = {"VRAM_CAPACITY": {"status": "RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-P95": evidencia("E-VRAM-USED-P95", 7970, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
        }
        _, _, diagnosis = self.evaluar(evidences, params)
        recommendation = generar_recomendaciones(diagnosis)["vram"][0]["texto"]
        self.assertIn("Reduce un nivel la calidad de las texturas", recommendation)
        self.assertIn("tirones", recommendation)

    def test_vram_peak_observation_offers_cautious_texture_test(self):
        params = {"VRAM_CAPACITY": {"status": "RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-MAX": evidencia("E-VRAM-USED-MAX", 7990, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
        }
        _, _, diagnosis = self.evaluar(evidences, params)
        recommendation = generar_recomendaciones(diagnosis)["vram"][0]["texto"]
        self.assertIn("Si notas tirones", recommendation)
        self.assertIn("no demuestra", recommendation)

    def test_cpu_and_thread_occupancy_are_combined_in_diagnosis(self):
        evidences = {
            "E-CPU-USAGE-P95": evidencia("E-CPU-USAGE-P95", 98.6, "%"),
            "E-CPU-THREAD-USAGE-P95": evidencia(
                "E-CPU-THREAD-USAGE-P95", 99.9, "%"
            ),
        }
        _, _, diagnosis = self.evaluar(evidences)
        lines = _diagnosis_lines(diagnosis)
        cpu_lines = [
            line for line in lines
            if "alta ocupación de CPU" in line
        ]
        self.assertEqual(len(cpu_lines), 1)
        self.assertIn("P95: 98.6 %", cpu_lines[0])
        self.assertIn("P95: 99.9 %", cpu_lines[0])
        self.assertIn("no demuestra", cpu_lines[0])

    def test_ram_peak_does_not_generate_sustained_pressure_recommendation(self):
        params = {"RAM_CAPACITY": {"status": "RESUELTO", "value": 16000}}
        evidences = {
            "E-RAM-USED-MAX": evidencia("E-RAM-USED-MAX", 15970, "MB"),
            "E-RAM-CAPACITY": evidencia("E-RAM-CAPACITY", 16000, "MB"),
        }
        _, evaluations, diagnosis = self.evaluar(evidences, params)
        self.assertTrue(any(e["estado"] == "RESPALDADA" for e in evaluations.values()))
        self.assertFalse(generar_recomendaciones(diagnosis)["ram"])

    def test_gpu_thermal_limit_generates_recommendation(self):
        evidences = {
            "E-GPU-EDGE-TEMP-MAX": evidencia("E-GPU-EDGE-TEMP-MAX", 90, "°C"),
            "E-GPU-EDGE-LIMIT": evidencia("E-GPU-EDGE-LIMIT", 90, "°C"),
        }
        _, evaluations, diagnosis = self.evaluar(evidences)
        self.assertTrue(any(e["estado"] == "RESPALDADA" for e in evaluations.values()))
        self.assertEqual(diagnosis["estado"], "OBSERVACION_RESPALDADA")
        self.assertTrue(generar_recomendaciones(diagnosis)["gpu"])

    def test_cpu_high_occupancy_is_observation_only(self):
        evidences = {"E-CPU-USAGE-P95": evidencia("E-CPU-USAGE-P95", 97, "%")}
        _, evaluations, diagnosis = self.evaluar(evidences)
        self.assertEqual(diagnosis["estado"], "OBSERVACION_RESPALDADA")
        self.assertEqual(
            diagnosis["interpretacion"]["hipotesis_observacionales_respaldadas"],
            list(evaluations),
        )
        self.assertFalse(any(generar_recomendaciones(diagnosis).values()))

    def test_cpu_tjunction_generates_recommendation(self):
        params = {"CPU_TJUNCTION_LIMIT": {"status": "RESUELTO", "value": 100}}
        evidences = {
            "E-CPU-TEMP-MAX": evidencia("E-CPU-TEMP-MAX", 100, "°C"),
            "E-CPU-TJUNCTION-LIMIT": evidencia("E-CPU-TJUNCTION-LIMIT", 100, "°C"),
        }
        _, evaluations, diagnosis = self.evaluar(evidences, params)
        self.assertTrue(any(e["estado"] == "RESPALDADA" for e in evaluations.values()))
        self.assertEqual(diagnosis["estado"], "OBSERVACION_RESPALDADA")
        self.assertTrue(generar_recomendaciones(diagnosis)["cpu"])

    def test_cpu_tjunction_and_prochot_coincidence_is_observed(self):
        params = {
            "CPU_TJUNCTION_LIMIT": {"status": "RESUELTO", "value": 100}
        }
        data = {
            "cpu_temp": [99.0, 100.0, 101.0],
            "cpu_prochot": [1.0, 1.0, 0.0],
        }
        stats = calcular_estadisticas(data)
        evidences = extraer_evidencias(data, stats, parametros=params)
        hypotheses, evaluations, diagnosis = self.evaluar(evidences, params)

        self.assertIn(
            "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS",
            [item["tipo"] for item in hypotheses.values()],
        )
        result = next(
            item for item in evaluations.values()
            if item.get("hipotesis", {}).get("tipo")
            == "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS"
        )
        self.assertEqual(result["estado"], "RESPALDADA")
        self.assertEqual(
            result["valores_evaluacion"][
                "cpu_tjunction_prochot_coincident_samples"
            ],
            1,
        )
        diagnosis_text = " ".join(_diagnosis_lines(diagnosis))
        self.assertIn("Coincidieron temperatura CPU en Tjunction", diagnosis_text)
        self.assertIn("ni confirma una pérdida de rendimiento", diagnosis_text)
        self.assertNotIn("HWiNFO registró IA: PROCHOT activo", diagnosis_text)
        self.assertNotIn("Observación: la temperatura máxima del CPU", diagnosis_text)
        recommendation = generar_recomendaciones(diagnosis)["cpu"][0]["texto"]
        self.assertIn("se registró una señal de protección del procesador", recommendation)

    def test_cpu_tjunction_and_prochot_noncoincident_signals_do_not_combine(self):
        params = {
            "CPU_TJUNCTION_LIMIT": {"status": "RESUELTO", "value": 100}
        }
        data = {
            "cpu_temp": [99.0, 101.0],
            "cpu_prochot": [1.0, 0.0],
        }
        stats = calcular_estadisticas(data)
        evidences = extraer_evidencias(data, stats, parametros=params)
        hypotheses = generar_hipotesis(evidences, params)
        self.assertFalse(any(
            item["tipo"] == "CPU_TJUNCTION_PROCHOT_COINCIDENTES_OBSERVADOS"
            for item in hypotheses.values()
        ))

    def test_commit_peak_includes_aligned_physical_memory_context(self):
        data = {
            "virtual_memory_committed": [9600.0, 9800.0],
            "virtual_memory_available": [400.0, 200.0],
            "physical_memory_available": [6000.0, 5500.0],
        }
        stats = calcular_estadisticas(data)
        self.assertEqual(
            stats["memory_commit"]["physical_memory_available_at_peak_mb"],
            5500.0,
        )
        evidences = extraer_evidencias(data, stats, parametros={})
        _, _, diagnosis = self.evaluar(evidences)
        diagnosis_text = " ".join(_diagnosis_lines(diagnosis))
        self.assertIn("RAM física disponible en ese punto: 5500 MB", diagnosis_text)
        recommendation = generar_recomendaciones(diagnosis)["sistema"][0]["texto"]
        self.assertIn("RAM física disponible", recommendation)
        self.assertIn("fallos de página duros por segundo", recommendation)

    def test_gpu_high_occupancy_is_observation_only(self):
        evidences = {"E-GPU-USAGE-P95": evidencia("E-GPU-USAGE-P95", 96, "%")}
        _, evaluations, diagnosis = self.evaluar(evidences)
        self.assertEqual(diagnosis["estado"], "OBSERVACION_RESPALDADA")
        self.assertFalse(any(generar_recomendaciones(diagnosis).values()))

    def test_missing_gpu_sensor_does_not_create_evidence_or_hypothesis(self):
        stats = calcular_estadisticas({"gpu_usage": [float("nan"), float("inf")]})
        evidences = extraer_evidencias({}, stats, parametros={})
        hypotheses = generar_hipotesis(evidences, {})
        self.assertIsNone(stats["gpu_usage"]["avg"])
        self.assertNotIn("E-GPU-USAGE-P95", evidences)
        self.assertFalse(
            any(h["tipo"] == "ALTA_OCUPACION_GPU_OBSERVADA" for h in hypotheses.values())
        )

    def test_non_finite_cpu_sensor_does_not_create_evidence_or_hypothesis(self):
        stats = calcular_estadisticas({"cpu_usage": [float("nan"), float("inf")]})
        evidences = extraer_evidencias({}, stats, parametros={})
        hypotheses = generar_hipotesis(evidences, {})
        self.assertIsNone(stats["cpu_usage"]["avg"])
        self.assertNotIn("E-CPU-USAGE-P95", evidences)
        self.assertFalse(
            any(h["tipo"] == "ALTA_OCUPACION_CPU_OBSERVADA" for h in hypotheses.values())
        )

    def test_safe_memory_usage_does_not_generate_capacity_hypothesis(self):
        params = {"VRAM_CAPACITY": {"status": "RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-MAX": evidencia("E-VRAM-USED-MAX", 7000, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)

    def test_gpu_occupancy_boundary_is_inclusive_at_95_percent(self):
        evidences = {"E-GPU-USAGE-P95": evidencia("E-GPU-USAGE-P95", 95, "%")}
        hypotheses, evaluations, diagnosis = self.evaluar(evidences)
        self.assertEqual(len(hypotheses), 1)
        self.assertEqual(next(iter(evaluations.values()))["estado"], "RESPALDADA")
        self.assertEqual(diagnosis["estado"], "OBSERVACION_RESPALDADA")

    def test_gpu_occupancy_below_boundary_does_not_form_hypothesis(self):
        evidences = {"E-GPU-USAGE-P95": evidencia("E-GPU-USAGE-P95", 94.99, "%")}
        hypotheses, _, _ = self.evaluar(evidences)
        self.assertFalse(hypotheses)

    def test_vram_capacity_boundary_is_inclusive_at_50_mb_margin(self):
        params = {"VRAM_CAPACITY": {"status": "RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-MAX": evidencia("E-VRAM-USED-MAX", 7950, "MB"),
            "E-VRAM-USED-P95": evidencia("E-VRAM-USED-P95", 7950, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
        }
        hypotheses, evaluations, _ = self.evaluar(evidences, params)
        self.assertEqual(len(hypotheses), 2)
        pressure_ids = [
            hypothesis_id
            for hypothesis_id, item in hypotheses.items()
            if item["tipo"] == "PRESION_CAPACIDAD_VRAM"
        ]
        self.assertEqual(len(pressure_ids), 1)
        self.assertEqual(evaluations[pressure_ids[0]]["estado"], "RESPALDADA")

    def test_unresolved_vram_capacity_does_not_form_hypothesis(self):
        params = {"VRAM_CAPACITY": {"status": "NO_RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-MAX": evidencia("E-VRAM-USED-MAX", 7990, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)

    def test_observation_and_diagnostic_hypotheses_coexist(self):
        params = {"VRAM_CAPACITY": {"status": "RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-MAX": evidencia("E-VRAM-USED-MAX", 7990, "MB"),
            "E-VRAM-USED-P95": evidencia("E-VRAM-USED-P95", 7990, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
            "E-GPU-USAGE-P95": evidencia("E-GPU-USAGE-P95", 97, "%"),
        }
        _, _, diagnosis = self.evaluar(evidences, params)
        self.assertEqual(diagnosis["estado"], "DIAGNOSTICO_RESPALDADO")
        self.assertTrue(diagnosis["interpretacion"]["hipotesis_observacionales_respaldadas"])
        self.assertTrue(diagnosis["interpretacion"]["hipotesis_diagnosticas_respaldadas"])
        self.assertTrue(generar_recomendaciones(diagnosis)["vram"])
        self.assertFalse(generar_recomendaciones(diagnosis)["gpu"])


    def test_vram_just_outside_50_mb_margin_does_not_form_hypothesis(self):
        params = {"VRAM_CAPACITY": {"status": "RESUELTO", "value": 8000}}
        evidences = {
            "E-VRAM-USED-MAX": evidencia("E-VRAM-USED-MAX", 7949.99, "MB"),
            "E-VRAM-CAPACITY": evidencia("E-VRAM-CAPACITY", 8000, "MB"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)

    def test_ram_peak_boundary_does_not_generate_sustained_pressure_recommendation(self):
        params = {"RAM_CAPACITY": {"status": "RESUELTO", "value": 16000}}
        evidences = {
            "E-RAM-USED-MAX": evidencia("E-RAM-USED-MAX", 15950, "MB"),
            "E-RAM-CAPACITY": evidencia("E-RAM-CAPACITY", 16000, "MB"),
        }
        hypotheses, evaluations, diagnosis = self.evaluar(evidences, params)
        self.assertEqual(len(hypotheses), 1)
        self.assertEqual(next(iter(evaluations.values()))["estado"], "RESPALDADA")
        self.assertFalse(generar_recomendaciones(diagnosis)["ram"])

    def test_ram_just_outside_50_mb_margin_does_not_form_hypothesis(self):
        params = {"RAM_CAPACITY": {"status": "RESUELTO", "value": 16000}}
        evidences = {
            "E-RAM-USED-MAX": evidencia("E-RAM-USED-MAX", 15949.99, "MB"),
            "E-RAM-CAPACITY": evidencia("E-RAM-CAPACITY", 16000, "MB"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)

    def test_missing_ram_capacity_does_not_form_hypothesis(self):
        params = {"RAM_CAPACITY": {"status": "NO_RESUELTO", "value": None}}
        evidences = {
            "E-RAM-USED-MAX": evidencia("E-RAM-USED-MAX", 15999, "MB"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)

    def test_gpu_hotspot_alone_can_trigger_thermal_rule(self):
        evidences = {
            "E-GPU-HOTSPOT-TEMP-MAX": evidencia("E-GPU-HOTSPOT-TEMP-MAX", 109, "°C"),
            "E-GPU-HOTSPOT-LIMIT": evidencia("E-GPU-HOTSPOT-LIMIT", 109, "°C"),
        }
        hypotheses, evaluations, diagnosis = self.evaluar(evidences)
        self.assertEqual(len(hypotheses), 1)
        self.assertEqual(next(iter(evaluations.values()))["estado"], "RESPALDADA")
        self.assertTrue(generar_recomendaciones(diagnosis)["gpu"])

    def test_gpu_temperatures_below_both_limits_do_not_form_hypothesis(self):
        evidences = {
            "E-GPU-EDGE-TEMP-MAX": evidencia("E-GPU-EDGE-TEMP-MAX", 89.99, "°C"),
            "E-GPU-EDGE-LIMIT": evidencia("E-GPU-EDGE-LIMIT", 90, "°C"),
            "E-GPU-HOTSPOT-TEMP-MAX": evidencia("E-GPU-HOTSPOT-TEMP-MAX", 108.99, "°C"),
            "E-GPU-HOTSPOT-LIMIT": evidencia("E-GPU-HOTSPOT-LIMIT", 109, "°C"),
        }
        hypotheses, _, _ = self.evaluar(evidences)
        self.assertFalse(hypotheses)

    def test_missing_gpu_thermal_limit_does_not_form_hypothesis(self):
        evidences = {
            "E-GPU-EDGE-TEMP-MAX": evidencia("E-GPU-EDGE-TEMP-MAX", 100, "°C"),
        }
        hypotheses, _, _ = self.evaluar(evidences)
        self.assertFalse(hypotheses)

    def test_cpu_occupancy_boundary_is_inclusive_without_recommendation(self):
        evidences = {"E-CPU-USAGE-P95": evidencia("E-CPU-USAGE-P95", 95, "%")}
        hypotheses, evaluations, diagnosis = self.evaluar(evidences)
        self.assertEqual(len(hypotheses), 1)
        self.assertEqual(next(iter(evaluations.values()))["estado"], "RESPALDADA")
        self.assertEqual(diagnosis["estado"], "OBSERVACION_RESPALDADA")
        self.assertFalse(any(generar_recomendaciones(diagnosis).values()))

    def test_cpu_occupancy_below_95_percent_does_not_form_hypothesis(self):
        evidences = {"E-CPU-USAGE-P95": evidencia("E-CPU-USAGE-P95", 94.99, "%")}
        hypotheses, _, _ = self.evaluar(evidences)
        self.assertFalse(hypotheses)

    def test_cpu_temperature_below_tjunction_does_not_form_hypothesis(self):
        params = {"CPU_TJUNCTION_LIMIT": {"status": "RESUELTO", "value": 100}}
        evidences = {
            "E-CPU-TEMP-MAX": evidencia("E-CPU-TEMP-MAX", 99.99, "°C"),
            "E-CPU-TJUNCTION-LIMIT": evidencia("E-CPU-TJUNCTION-LIMIT", 100, "°C"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)

    def test_unresolved_cpu_tjunction_does_not_form_hypothesis(self):
        params = {"CPU_TJUNCTION_LIMIT": {"status": "NO_RESUELTO", "value": None}}
        evidences = {
            "E-CPU-TEMP-MAX": evidencia("E-CPU-TEMP-MAX", 100, "°C"),
            "E-CPU-TJUNCTION-LIMIT": evidencia("E-CPU-TJUNCTION-LIMIT", 100, "°C"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)

    def test_missing_cpu_temperature_does_not_form_hypothesis(self):
        params = {"CPU_TJUNCTION_LIMIT": {"status": "RESUELTO", "value": 100}}
        evidences = {
            "E-CPU-TJUNCTION-LIMIT": evidencia("E-CPU-TJUNCTION-LIMIT", 100, "°C"),
        }
        hypotheses, _, _ = self.evaluar(evidences, params)
        self.assertFalse(hypotheses)


if __name__ == "__main__":
    unittest.main()
