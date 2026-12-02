"""Integración del controlador visual con las trayectorias y contactos de MuJoCo."""

import unittest
from collections.abc import Callable
from importlib.util import find_spec
from unittest.mock import patch

import cv2
import numpy as np

if find_spec("scipy"):
    from seguimiento.demo import DESPLAZAMIENTO_TARDIO, Demo
    from seguimiento.ensayo_correccion import PUNTOS
    from seguimiento.manipulacion import MODELOS, PIEZAS, puntuar_ciclo


class SeguidorPorTono:
    """Doble sin pesos que sigue regiones RGB del mismo tono cerca del clic."""

    def seleccionar(self, imagen: np.ndarray, x: int, y: int) -> np.ndarray:
        """Recuerda la ubicación y el color del píxel indicado."""
        self.punto = (x, y)
        self.tono = int(cv2.cvtColor(imagen, cv2.COLOR_RGB2HSV)[y, x, 0])
        return self.actualizar(imagen)

    def actualizar(self, imagen: np.ndarray) -> np.ndarray:
        """Devuelve la región válida más cercana o una máscara vacía."""
        tono, sat, _ = cv2.split(cv2.cvtColor(imagen, cv2.COLOR_RGB2HSV))
        distancia = np.abs(tono.astype(int) - self.tono)
        color = ((np.minimum(distancia, 180 - distancia) <= 8) & (sat >= 75)).astype("uint8")
        _, etiquetas, datos, centros = cv2.connectedComponentsWithStats(color)
        componentes = 1 + np.flatnonzero(datos[1:, cv2.CC_STAT_AREA] >= 600)
        if not len(componentes):
            return np.zeros_like(tono, dtype=bool)
        cerca = np.argmin(np.linalg.norm(centros[componentes] - self.punto, axis=1))
        return etiquetas == componentes[cerca]


@unittest.skipUnless(find_spec("scipy"), "La extensión de manipulación necesita SciPy")
class RecuperacionPruebas(unittest.TestCase):
    """Prueba el ciclo real con el estímulo visual determinista."""

    def _demos(self) -> list:
        demos = []
        for robot, modelo in MODELOS.items():
            if not modelo.is_file():
                continue
            demo = Demo(modelo, "cpu", robot, seguidor=SeguidorPorTono())
            self.addCleanup(demo.celda.cerrar)
            demos.append(demo)
        if not demos:
            self.skipTest("Faltan los modelos y las mallas. Ejecuta bash scripts/preparar_modelos.sh.")
        return demos

    def test_nominal_y_desplazamiento_tardio(self) -> None:
        """Los brazos depositan la pieza y el segundo punto registra el desplazamiento."""
        for demo in self._demos():
            for dx in (0, -15):
                with self.subTest(robot=demo.celda.robot.nombre, dx=dx):
                    sel = demo.seleccionar(*PUNTOS["azul"])
                    inicial = {nombre: demo.celda.datos.body(nombre).xpos.copy() for nombre in PIEZAS}
                    eventos: list[dict] = []
                    muestras = list(
                        demo.movimiento(
                            sel,
                            {},
                            corregir=True,
                            robusto=True,
                            momento=DESPLAZAMIENTO_TARDIO,
                            desplazamiento_mm=(dx, 0),
                            eventos=eventos,
                        )
                    )
                    self.assertTrue(puntuar_ciclo("azul", inicial, muestras)["exito"])
                    self.assertEqual([e["t_sim_s"] for e in eventos if e["evento"] == "revision"], [0.3, 0.5])
                    if dx:
                        self.assertTrue(
                            any(e["evento"] == "consigna_actualizada" and e["t_sim_s"] == 0.5 for e in eventos)
                        )

    def test_ocultacion_con_identidad_clara_y_ambigua(self) -> None:
        """Recupera una pieza única y mantiene la pinza abierta si hay un gemelo."""
        for demo in self._demos():
            for gemelos in (False, True):
                with self.subTest(robot=demo.celda.robot.nombre, gemelos=gemelos):
                    sel = demo.seleccionar(*PUNTOS["azul"], gemelos=gemelos)
                    inicial = {nombre: demo.celda.datos.body(nombre).xpos.copy() for nombre in PIEZAS}
                    control: dict = {}
                    eventos: list[dict] = []
                    muestras = list(
                        demo.movimiento(
                            sel, control, corregir=True, robusto=True, ocluir_revision=True, eventos=eventos
                        )
                    )
                    self.assertIn("Retirada de visión", [m.fase for m in muestras])
                    self.assertEqual(puntuar_ciclo("azul", inicial, muestras)["exito"], not gemelos)
                    if gemelos:
                        self.assertEqual(control["recuperacion"], "requiere_clic")
                        self.assertEqual(eventos[-1]["evento"], "confirmacion_requerida")
                        self.assertNotIn("Agarre", [m.fase for m in muestras])
                        self.assertAlmostEqual(demo.celda.datos.ctrl[-1], demo.celda.robot.abierto)
                    else:
                        self.assertEqual(control["recuperacion"], "automatica")

    def test_segunda_perdida_solicita_confirmacion(self) -> None:
        """Ante otra pérdida tras reanudar, vuelve a aparcar y espera al operador."""
        for demo in self._demos():
            with self.subTest(robot=demo.celda.robot.nombre):
                sel = demo.seleccionar(*PUNTOS["azul"])
                lecturas = 0

                def perder_al_reanudar(
                    imagen: np.ndarray, actualizar: Callable[[np.ndarray], np.ndarray] = demo.seguidor.actualizar
                ) -> np.ndarray:
                    nonlocal lecturas
                    lecturas += 1
                    return np.zeros(imagen.shape[:2], dtype=bool) if lecturas == 3 else actualizar(imagen)

                control: dict = {}
                eventos: list[dict] = []
                with patch.object(demo.seguidor, "actualizar", side_effect=perder_al_reanudar):
                    muestras = list(
                        demo.movimiento(
                            sel, control, corregir=True, robusto=True, ocluir_revision=True, eventos=eventos
                        )
                    )
                self.assertEqual(sum(e["evento"] == "perdida_de_vision" for e in eventos), 2)
                self.assertEqual(sum(e["evento"] == "recuperacion_automatica" for e in eventos), 1)
                self.assertEqual(control["recuperacion"], "requiere_clic")
                self.assertNotIn("Agarre", [m.fase for m in muestras])
                self.assertAlmostEqual(demo.celda.datos.ctrl[-1], demo.celda.robot.abierto)

    def test_so101_cubo_pequeno_con_desplazamiento_tardio(self) -> None:
        """Conserva el cubo de 27 mm girado durante el traslado y el depósito."""
        modelo = MODELOS["so101"]
        if not modelo.is_file():
            self.skipTest("Faltan el modelo y las mallas del SO-101.")
        demo = Demo(modelo, "cpu", lado_mm=27, seguidor=SeguidorPorTono())
        self.addCleanup(demo.celda.cerrar)
        for pieza in PIEZAS:
            with self.subTest(pieza=pieza):
                seleccion = demo.seleccionar(*PUNTOS[pieza])
                iniciales = {nombre: demo.celda.datos.body(nombre).xpos.copy() for nombre in PIEZAS}
                muestras = list(
                    demo.movimiento(
                        seleccion,
                        {},
                        corregir=True,
                        robusto=True,
                        momento=DESPLAZAMIENTO_TARDIO,
                        intervencion=lambda pieza=pieza: demo.celda.desplazar_pieza(pieza, -14, -4, giro_deg=-12),
                    )
                )
                self.assertTrue(puntuar_ciclo(pieza, iniciales, muestras)["exito"])
