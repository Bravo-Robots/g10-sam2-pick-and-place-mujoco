"""Regresiones de la verificación de la máscara en la zona de depósito."""

import unittest
from importlib.util import find_spec
from unittest.mock import Mock

import numpy as np

if find_spec("scipy"):
    from seguimiento.verificacion_deposito import verificar_deposito


@unittest.skipUnless(find_spec("scipy"), "La extensión de manipulación necesita SciPy")
class DepositoVisualPruebas(unittest.TestCase):
    """Separa una máscara en B de una máscara perdida o fuera de destino."""

    def test_confirma_mascara_dentro_de_b(self) -> None:
        """El centro de una máscara entera debe caer cerca del centro de la zona verde."""
        celda = Mock()
        celda.pixel_a_banco.return_value = np.array([0.128, -0.065])
        resultado = verificar_deposito(celda, np.ones((40, 40), bool), 1600)
        self.assertEqual(resultado, {"estado": "confirmado", "xy_mm": [128.0, -65.0], "error_mm": 6.0})

    def test_rechaza_mascara_fuera_de_b(self) -> None:
        """Una máscara de tamaño correcto en el punto de recogida no acredita el depósito."""
        celda = Mock()
        celda.pixel_a_banco.return_value = np.array([0.071, 0.010])
        resultado = verificar_deposito(celda, np.ones((40, 40), bool), 1600)
        self.assertEqual(resultado["estado"], "fuera_de_destino")

    def test_rechaza_mascaras_incompletas(self) -> None:
        """Una máscara vacía, pequeña o mezclada con otra pieza requiere revisión."""
        celda = Mock()
        for mascara, area in (
            (np.zeros((50, 50), bool), 0),
            (np.ones((20, 20), bool), 1600),
            (np.ones((50, 50), bool), 1600),
        ):
            self.assertEqual(verificar_deposito(celda, mascara, area), {"estado": "mascara_insuficiente"})
        celda.pixel_a_banco.assert_not_called()
