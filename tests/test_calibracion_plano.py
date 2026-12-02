"""Comprueba la calibración planar sin una cámara conectada."""

import csv
import tempfile
import unittest
from pathlib import Path

from seguimiento.calibracion_plano import COLUMNAS, calibrar


class CalibracionPlanoPruebas(unittest.TestCase):
    """Evalúa un patrón sintético y el rechazo de datos no independientes."""

    def test_plano_y_control_independiente(self) -> None:
        """La calibración exacta pasa y el error observado rechaza la medición."""
        with tempfile.TemporaryDirectory() as carpeta:
            ajuste = Path(carpeta) / "ajuste.csv"
            prueba = Path(carpeta) / "prueba.csv"
            for ruta, puntos in (
                (ajuste, [(0, 0), (100, 0), (0, 100), (100, 100)]),
                (prueba, [(20, 20), (80, 20), (20, 80), (80, 80)]),
            ):
                with ruta.open("w", newline="", encoding="utf-8") as archivo:
                    csv.writer(archivo).writerows([COLUMNAS, *((u, v, u / 2, v / 4) for u, v in puntos)])

            valida = calibrar(ajuste, prueba)
            self.assertTrue(valida["apta"])
            self.assertAlmostEqual(valida["rmse_mm"], 0.0)
            prueba.write_text(
                prueba.read_text(encoding="utf-8").replace("80,80,40.0,20.0", "80,80,50,20"), encoding="utf-8"
            )
            self.assertFalse(calibrar(ajuste, prueba)["apta"])
            with self.assertRaisesRegex(ValueError, "puntos físicos diferentes"):
                calibrar(ajuste, ajuste)
