"""Pruebas que renderizan con MuJoCo: verdad de referencia y bucle completo."""

import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from seguimiento import escena, evaluacion, guion, media, metricas
from seguimiento.config import cargar, semillas

FOTOGRAMAS = 40


class EscenaPruebas(unittest.TestCase):
    """Geometría visible en cada condición."""

    @classmethod
    def setUpClass(cls) -> None:
        """Renderiza una secuencia corta por condición."""
        cls.config = cargar()
        cls.semilla = semillas(cls.config)[0]
        cls.secuencias = {c: list(escena.secuencia(cls.semilla, c, cls.config, FOTOGRAMAS)) for c in guion.CONDICIONES}

    def test_formatos(self) -> None:
        """Imagen RGB y máscara booleana del tamaño configurado."""
        fotograma = self.secuencias["estable"][0]
        forma = (self.config["imagen"]["alto"], self.config["imagen"]["ancho"])
        self.assertEqual(fotograma.imagen.shape, (*forma, 3))
        self.assertEqual(fotograma.mascara.shape, forma)
        self.assertEqual(fotograma.mascara.dtype, bool)

    def test_visible_al_empezar_y_siempre_en_estable(self) -> None:
        """El objetivo se puede señalar en todas las condiciones y no se pierde en la estable."""
        minima = self.config["metricas"]["area_minima"]
        for nombre, secuencia in self.secuencias.items():
            margen = 3 if nombre == "pequeno" else 10
            self.assertGreater(secuencia[0].mascara.sum(), margen * minima, nombre)
        self.assertTrue(all(f.fraccion_visible > 0.95 for f in self.secuencias["estable"]))

    def test_oclusion_y_salida_ocultan_y_devuelven_el_objetivo(self) -> None:
        """La barra tapa más del 90 % en algún momento, la salida lo saca, y ambas lo devuelven."""
        for nombre, limite in (("oclusion", 0.1), ("salida", 0.0)):
            fracciones = [f.fraccion_visible for f in self.secuencias[nombre]]
            self.assertLessEqual(min(fracciones), limite, nombre)
            self.assertGreater(fracciones[-1], 0.95, nombre)

    def test_pequeno_reduce_el_area(self) -> None:
        """El objetivo reducido ocupa menos de un cuarto que en su referencia."""
        pequeno = self.secuencias["pequeno"][0].mascara.sum()
        self.assertLess(pequeno, 0.25 * self.secuencias["movimiento"][0].mascara.sum())

    def test_camuflaje_y_degradada_solo_cambian_la_imagen(self) -> None:
        """Comparten la verdad con la referencia, pero no los píxeles."""
        referencia = self.secuencias["movimiento"]
        for nombre in ("camuflaje", "degradada"):
            for a, b in zip(self.secuencias[nombre], referencia, strict=True):
                np.testing.assert_array_equal(a.mascara, b.mascara, nombre)
            self.assertFalse(np.array_equal(self.secuencias[nombre][5].imagen, referencia[5].imagen), nombre)

    def test_camuflaje_acerca_el_color_al_de_la_mesa(self) -> None:
        """El tono medio del objetivo se parece al del entorno mucho más que en la referencia."""

        def contraste(fotograma: escena.Fotograma) -> float:
            ampliada = cv2.dilate(fotograma.mascara.astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool)
            dentro = fotograma.imagen[fotograma.mascara].mean(axis=0)
            fuera = fotograma.imagen[ampliada & ~fotograma.mascara].mean(axis=0)
            return float(np.linalg.norm(dentro - fuera))

        camuflado = contraste(self.secuencias["camuflaje"][0])
        self.assertLess(camuflado, 0.5 * contraste(self.secuencias["movimiento"][0]))

    def test_oculto_tapa_del_todo_durante_un_tramo_largo(self) -> None:
        """Al menos un tercio de la secuencia queda sin ningún píxel visible."""
        ocultos = sum(not f.mascara.any() for f in self.secuencias["oculto"])
        self.assertGreaterEqual(ocultos, FOTOGRAMAS // 3)

    def test_mascara_sin_pixeles_ajenos(self) -> None:
        """Con objetos iguales en escena, la máscara inicial es una sola región sin restos sobre ellos.

        Regresión: con antialias en la segmentación, los bordes de los objetos iguales al
        objetivo aparecían dentro de su máscara.
        """
        for semilla in semillas(self.config):
            primero = next(escena.secuencia(semilla, "distractores", self.config, 2))
            regiones, _ = cv2.connectedComponents(primero.mascara.astype(np.uint8))
            self.assertEqual(regiones - 1, 1, semilla)

    def test_el_objetivo_reaparece_en_otro_sitio(self) -> None:
        """Repetir la máscara inicial no basta tras una oclusión o una salida."""
        for nombre in ("oclusion", "salida", "oculto", "cruce"):
            secuencia = self.secuencias[nombre]
            self.assertLess(metricas.iou(secuencia[0].mascara, secuencia[-1].mascara), 0.3, nombre)

    def test_salida_deja_la_mascara_vacia(self) -> None:
        """Fuera del encuadre no hay ningún píxel verdadero."""
        areas = [f.mascara.sum() for f in self.secuencias["salida"]]
        self.assertEqual(min(areas), 0)

    def test_luz_oscurece(self) -> None:
        """El brillo medio baja a menos de la mitad en el centro de la secuencia."""
        brillo = [f.imagen.mean() for f in self.secuencias["luz"]]
        self.assertLess(brillo[FOTOGRAMAS // 2], 0.5 * brillo[0])

    def test_reproducible(self) -> None:
        """Repetir semilla y condición da las mismas máscaras e imágenes."""
        otra = list(escena.secuencia(self.semilla, "oclusion", self.config, FOTOGRAMAS))
        for a, b in zip(self.secuencias["oclusion"], otra, strict=True):
            np.testing.assert_array_equal(a.mascara, b.mascara)
            # Los controladores gráficos pueden variar un nivel de gris en algún borde.
            self.assertLess(np.abs(a.imagen.astype(int) - b.imagen).mean(), 0.5)


class BuclePruebas(unittest.TestCase):
    """De la escena al informe y al vídeo."""

    def test_evaluacion_completa(self) -> None:
        """El informe tiene una fila por seguidor y el flujo supera al estático con movimiento."""
        config = cargar()
        informe = evaluacion.ejecutar(
            config, semillas(config)[:1], ["movimiento"], ["estatico", "flujo"], fotogramas=FOTOGRAMAS
        )
        resumen = informe["resumen"]["movimiento"]
        self.assertGreater(resumen["flujo"]["iou_visible"]["media"], resumen["estatico"]["iou_visible"]["media"])
        self.assertEqual(informe["secuencias"][0]["seguidores"]["flujo"]["fotogramas"], FOTOGRAMAS - 1)

    def test_grabacion(self) -> None:
        """Se escriben vídeo y mosaico no vacíos."""
        config = cargar()
        with tempfile.TemporaryDirectory() as carpeta:
            rutas = media.grabar(semillas(config)[0], "oclusion", ["color"], config, Path(carpeta), fotogramas=10)
            self.assertEqual([r.suffix for r in rutas], [".mp4", ".png"])
            self.assertTrue(all(r.stat().st_size > 1000 for r in rutas))


if __name__ == "__main__":
    unittest.main()
