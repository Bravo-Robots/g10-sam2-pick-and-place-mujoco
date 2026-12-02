"""Regresiones de la verificación de la máscara en la zona de depósito."""

import unittest
from importlib.util import find_spec
from unittest.mock import Mock

import numpy as np

if find_spec("scipy"):
    from seguimiento.manipulacion import DESTINO
    from seguimiento.verificacion_deposito import VerificadorDeposito, verificar_deposito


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

    def test_confirma_cambio_rgb_estable_y_con_tono(self) -> None:
        """Tras perder SAM, exige que el cambio de color permanezca dos fotogramas."""
        celda = Mock()
        celda.pixel_a_banco.return_value = DESTINO
        anterior = np.zeros((80, 80, 3), dtype=np.uint8)
        imagen = anterior.copy()
        imagen[20:40, 20:40] = (0, 0, 255)
        vacia = np.zeros(imagen.shape[:2], dtype=bool)
        verificador = VerificadorDeposito(celda, anterior, 120, 400)
        self.assertEqual(verificador.comprobar(imagen, vacia)[0]["estado"], "cambio_no_confirmado")
        self.assertEqual(verificador.comprobar(anterior, vacia)[0]["estado"], "mascara_insuficiente")
        self.assertEqual(verificador.comprobar(imagen, vacia)[0]["estado"], "cambio_no_confirmado")
        resultado, mascara = verificador.comprobar(imagen, vacia)
        self.assertEqual(resultado["estado"], "confirmado")
        self.assertEqual(resultado["metodo"], "cambio_rgb")
        self.assertEqual(resultado["estado_seguimiento"], "mascara_insuficiente")
        self.assertEqual(mascara.sum(), 400)
        self.assertEqual(verificador.comprobar(imagen, mascara)[0]["metodo"], "sam2")

    def test_pieza_preexistente_color_erroneo_y_dos_regiones(self) -> None:
        """Una coincidencia engañosa del seguidor no basta para confirmar un depósito."""
        celda = Mock()
        celda.pixel_a_banco.return_value = DESTINO
        vacia = np.zeros((100, 100, 3), dtype=np.uint8)
        azul = vacia.copy()
        azul[20:40, 20:40] = (0, 0, 255)
        seguimiento = azul[..., 2] > 0
        naranja = vacia.copy()
        naranja[20:40, 20:40] = (255, 128, 0)
        dos = azul.copy()
        dos[55:75, 55:75] = (0, 0, 255)
        for inicial, imagen in ((azul, azul), (vacia, naranja), (vacia, dos)):
            with self.subTest(coincide=np.array_equal(inicial, imagen), pixeles=np.count_nonzero(imagen)):
                verificador = VerificadorDeposito(celda, inicial, 120, 400)
                for _ in range(2):
                    self.assertEqual(verificador.comprobar(imagen, seguimiento)[0]["estado"], "cambio_no_confirmado")
