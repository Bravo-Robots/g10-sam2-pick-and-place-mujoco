"""Regresiones de las métricas y perturbaciones del banco robotizado."""

import unittest
from importlib.util import find_spec

import numpy as np

if find_spec("scipy"):
    from seguimiento.ensayo_celda import Toma, _clic, _f, _imagen


@unittest.skipUnless(find_spec("scipy"), "La extensión de manipulación necesita SciPy")
class MetricasCeldaPruebas(unittest.TestCase):
    """Verifica el umbral de contorno y la generación del estímulo."""

    def test_contorno_tolerancia_y_vacio(self) -> None:
        """El contorno coincide dentro de seis píxeles y una máscara vacía falla."""
        real = np.zeros((40, 40), bool)
        real[10:20, 10:20] = True
        cerca = np.roll(real, 4, axis=1)
        lejos = np.roll(real, 20, axis=1)
        self.assertEqual(_f(real, real), 1.0)
        self.assertEqual(_f(cerca, real), 1.0)
        self.assertEqual(_f(lejos, real), 0.0)
        self.assertEqual(_f(np.zeros_like(real), real), 0.0)

    def test_clic_es_interior(self) -> None:
        """Un desplazamiento exterior se proyecta al píxel visible más cercano."""
        real = np.zeros((30, 30), bool)
        real[10:16, 20:24] = True
        x, y = _clic(real, 12, 0)
        self.assertTrue(real[y, x])
        self.assertEqual(x, 23)

    def test_ruido_reproducible_y_gemelo(self) -> None:
        """La semilla reproduce el ruido y el gemelo lee la segunda captura."""
        img = np.full((30, 30, 3), 120, np.uint8)
        gemelo = np.full_like(img, 130)
        foto = Toma(0, "Selección", img, gemelo, {})
        np.testing.assert_array_equal(_imagen(foto, "gemelo", np.random.default_rng(42)), gemelo)
        uno = _imagen(foto, "combinado", np.random.default_rng(42))
        dos = _imagen(foto, "combinado", np.random.default_rng(42))
        np.testing.assert_array_equal(uno, dos)
        self.assertLess(float(uno.mean()), 60)


if __name__ == "__main__":
    unittest.main()
