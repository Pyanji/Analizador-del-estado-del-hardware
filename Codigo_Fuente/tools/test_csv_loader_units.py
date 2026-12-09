"""Pruebas de normalización de unidades para el sensor de VRAM."""

import contextlib
import io
import unittest

import pandas as pd

from loaders.csv_loader import _normalizar_unidad_vram


class VramUnitNormalizationTests(unittest.TestCase):
    def test_mb_and_mib_are_already_in_project_units(self):
        values = pd.Series([512.0, 1024.0])

        for header in (
            "Dedicated D3D GPU Memory [MB]",
            "Dedicated D3D GPU Memory [MiB]",
        ):
            with self.subTest(header=header):
                result = _normalizar_unidad_vram(values, header)
                pd.testing.assert_series_equal(result, values)

    def test_gib_is_converted_to_mb(self):
        values = pd.Series([1.0, 2.5])
        result = _normalizar_unidad_vram(
            values,
            "Dedicated D3D GPU Memory [GiB]",
        )

        pd.testing.assert_series_equal(
            result,
            pd.Series([1024.0, 2560.0]),
        )

    def test_ambiguous_gb_is_excluded(self):
        values = pd.Series([1.0, 2.0])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = _normalizar_unidad_vram(
                values,
                "Dedicated D3D GPU Memory [GB]",
            )

        self.assertTrue(result.isna().all())
        self.assertIn("Unidad de VRAM ausente o ambigua", output.getvalue())

    def test_missing_unit_is_excluded(self):
        values = pd.Series([512.0, 1024.0])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = _normalizar_unidad_vram(values, "vram_used")

        self.assertTrue(result.isna().all())
        self.assertIn("Se excluirá del análisis de capacidad", output.getvalue())

    def test_internal_vram_mb_name_is_accepted(self):
        values = pd.Series([512.0])
        result = _normalizar_unidad_vram(values, "vram_mb")

        pd.testing.assert_series_equal(result, values)


if __name__ == "__main__":
    unittest.main()
