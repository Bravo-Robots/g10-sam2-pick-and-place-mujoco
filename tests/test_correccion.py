"""Regresiones de la segunda observación de la pieza antes del agarre."""

import unittest
from importlib.util import find_spec
from unittest.mock import Mock

import numpy as np

if find_spec("scipy"):
    from seguimiento.correccion import ObservacionInvalida, comprobar_correccion
    from seguimiento.manipulacion import MODELOS, TIEMPO_REVISION, Celda


@unittest.skipUnless(find_spec("scipy"), "La extensión de manipulación necesita SciPy")
class CorreccionPruebas(unittest.TestCase):
    """Verifica el uso de la posición nueva y el rechazo de observaciones dudosas."""

    def test_actualiza_xy_admisible(self) -> None:
        """La corrección se mide en milímetros respecto a la posición del clic."""
        celda = Mock()
        celda.pixel_a_banco.return_value = np.array([0.081, 0.010])
        punto, distancia = comprobar_correccion(celda, np.ones((40, 40), bool), np.array([0.071, 0.010]), 1600)
        np.testing.assert_array_equal(punto, [0.081, 0.010])
        self.assertAlmostEqual(distancia, 10.0)

    def test_rechaza_ocultacion_y_salto_de_identidad(self) -> None:
        """Un fragmento o una detección demasiado distante impiden ejecutar el ajuste."""
        celda = Mock()
        inicial = np.array([0.071, 0.01])
        with self.assertRaisesRegex(ObservacionInvalida, "suficiente claridad"):
            comprobar_correccion(celda, np.ones((20, 20), bool), inicial, 1600)
        celda.pixel_a_banco.return_value = np.array([0.112, 0.010])
        with self.assertRaisesRegex(ObservacionInvalida, "demasiado lejos"):
            comprobar_correccion(celda, np.ones((40, 40), bool), inicial, 1600)

    def test_revision_invalida_impide_cerrar_pinza(self) -> None:
        """La trayectoria espera la revisión durante la aproximación."""
        if not MODELOS["so101"].is_file():
            self.skipTest("Faltan el modelo y las mallas del SO-101")
        celda = Celda(MODELOS["so101"])
        try:

            def observar() -> None:
                self.assertAlmostEqual(celda.datos.time, TIEMPO_REVISION)
                self.assertEqual(celda.datos.ctrl[-1], celda.robot.abierto)
                raise ObservacionInvalida("Pieza oculta")

            muestras = []
            with self.assertRaisesRegex(ObservacionInvalida, "Pieza oculta"):
                for muestra in celda.ciclo(np.array([0.071, 0.010]), cada=50, observar=observar):
                    muestras.append(muestra.fase)
            self.assertEqual(muestras, ["Aproximación"] * 3)
        finally:
            celda.cerrar()

    def test_openarm_restringe_apertura_solo_en_recogida(self) -> None:
        """La corrección estrecha los dedos en el descenso y conserva la apertura de suelta."""
        if not MODELOS["openarm"].is_file():
            self.skipTest("Faltan el modelo y las mallas del OpenArm")
        celda = Celda(MODELOS["openarm"], "openarm")
        try:
            apertura = celda.robot.apertura_recogida_rad
            self.assertIsNotNone(apertura)
            objetivo = np.array([0.071, 0.010])

            def observar() -> None:
                return None

            fases = {}
            for muestra in celda.ciclo(objetivo, cada=50, observar=observar, apertura_recogida_rad=apertura):
                fases[muestra.fase] = celda.datos.ctrl[-1]
            self.assertAlmostEqual(fases["Descenso"], apertura)
            self.assertAlmostEqual(fases["Agarre"], celda.robot.cerrado)
            self.assertAlmostEqual(fases["Apertura"], celda.robot.abierto)
        finally:
            celda.cerrar()
