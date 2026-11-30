"""Pruebas sin tarjeta gráfica: configuración, guion, métricas y seguidores."""

import contextlib
import io
import unittest

import numpy as np

from seguimiento import evaluacion, guion, metricas
from seguimiento.__main__ import main
from seguimiento.config import cargar, semillas
from seguimiento.seguidores import SEGUIDORES, crear

UMBRALES = {"area_minima": 10, "iou_perdida": 0.1, "iou_recuperado": 0.5}


def _cuadro(x: int, y: int, lado: int = 40) -> tuple[np.ndarray, np.ndarray]:
    """Imagen con un cuadrado rojo texturizado sobre fondo gris, y su máscara."""
    rng = np.random.default_rng(7)
    imagen = np.full((160, 220, 3), 120, np.uint8)
    mascara = np.zeros((160, 220), bool)
    mascara[y : y + lado, x : x + lado] = True
    ruido = rng.integers(-60, 60, size=(lado, lado, 1))
    imagen[y : y + lado, x : x + lado] = np.clip(np.array([200, 40, 40]) + ruido, 0, 255)
    return imagen, mascara


class ConfiguracionPruebas(unittest.TestCase):
    """Semillas y carga."""

    def test_semillas_separadas(self) -> None:
        """Los bloques de desarrollo y confirmatorio no comparten ninguna semilla."""
        config = cargar()
        self.assertFalse(set(semillas(config)) & set(semillas(config, confirmatorio=True)))


DIFICULTAD = cargar()["dificultad"]


def _guion(semilla: int, condicion: str, fotogramas: int) -> list[guion.Instante]:
    """Guion con la dificultad configurada."""
    return guion.generar(semilla, condicion, fotogramas, 30, DIFICULTAD)


class GuionPruebas(unittest.TestCase):
    """Trayectorias."""

    def test_reproducible(self) -> None:
        """La misma semilla produce el mismo guion y otra semilla, uno distinto."""
        a, b, c = (_guion(s, "movimiento", 20) for s in (1, 1, 2))
        np.testing.assert_array_equal(a[-1].camara, b[-1].camara)
        self.assertFalse(np.allclose(a[-1].camara, c[-1].camara))

    def test_inicio_sin_barra_y_con_luz_nominal(self) -> None:
        """En el fotograma de selección no hay oclusor ni cambio de luz."""
        for condicion in guion.CONDICIONES:
            primero = _guion(3, condicion, 40)[0]
            self.assertIsNone(primero.barra, condicion)
            self.assertIsNone(primero.pantalla, condicion)
            self.assertEqual(primero.luz, 1.0, condicion)

    def test_cada_condicion_activa_su_efecto(self) -> None:
        """La barra, la salida, la luz y los distractores solo actúan en su condición."""
        todas = {c: _guion(5, c, 60) for c in guion.CONDICIONES}
        for nombre, instantes in todas.items():
            self.assertEqual(any(i.barra is not None for i in instantes), nombre == "oclusion")
            self.assertEqual(min(i.luz for i in instantes) < 0.5, nombre == "luz")
            self.assertEqual(max(abs(i.mira[0]) for i in instantes) > 0.5, nombre == "salida")
            self.assertEqual(instantes[0].distractores is not None, nombre in ("distractores", "cruce"))
            self.assertEqual(any(i.pantalla is not None for i in instantes), nombre == "oculto")
        cercanos = [np.linalg.norm(i.distractores - i.objetivo, axis=1).min() for i in todas["distractores"]]
        self.assertLess(min(cercanos), 0.12)

    def test_dificiles_comparten_camara_con_su_referencia(self) -> None:
        """Cada condición difícil mueve la cámara igual que la condición con la que se compara."""
        for dificil, referencia in guion.REFERENCIA.items():
            with self.subTest(dificil):
                a, b = _guion(4, dificil, 30), _guion(4, referencia, 30)
                np.testing.assert_allclose([i.camara for i in a], [i.camara for i in b])

    def test_cruce_intercambia_las_posiciones(self) -> None:
        """El objetivo acaba donde empezó el gemelo y nunca se solapan sus bases."""
        instantes = _guion(6, "cruce", 60)
        primero, ultimo = instantes[0], instantes[-1]
        self.assertAlmostEqual(ultimo.objetivo[0], primero.distractores[0, 0])
        self.assertAlmostEqual(ultimo.distractores[0, 0], primero.objetivo[0])
        separacion = [np.linalg.norm(i.objetivo - i.distractores[0]) for i in instantes]
        self.assertGreaterEqual(min(separacion), DIFICULTAD["cruce_separacion"] - 1e-9)

    def test_rechaza_entradas_invalidas(self) -> None:
        """Condición desconocida o secuencia de un fotograma."""
        with self.assertRaises(ValueError):
            _guion(1, "niebla", 10)
        with self.assertRaises(ValueError):
            _guion(1, "estable", 1)


class MetricasPruebas(unittest.TestCase):
    """Definiciones del protocolo."""

    def test_iou(self) -> None:
        """Casos exactos, incluidas las máscaras vacías."""
        vacia = np.zeros((4, 4), bool)
        media = vacia.copy()
        media[:2] = True
        llena = ~vacia
        self.assertEqual(metricas.iou(vacia, vacia), 1.0)
        self.assertEqual(metricas.iou(vacia, llena), 0.0)
        self.assertEqual(metricas.iou(media, llena), 0.5)

    def test_ausencia_y_recuperacion(self) -> None:
        """Dos ausencias: se recupera la primera con un fotograma de demora y la segunda no."""
        verdad = [100, 0, 0, 100, 100, 0, 100, 100]
        prediccion = [100, 0, 100, 0, 100, 0, 0, 0]
        ious = [0.9, 1.0, 0.0, 0.0, 0.8, 1.0, 0.0, 0.0]
        m = metricas.resumir(ious, verdad, prediccion, **UMBRALES)
        self.assertEqual(m["ausencias_recuperables"], 2)
        self.assertEqual(m["recuperacion"], 0.5)
        self.assertEqual(m["fotogramas_hasta_recuperar"], 1.0)
        self.assertAlmostEqual(m["falsa_presencia"], 1 / 3)
        self.assertAlmostEqual(m["iou_visible"], 1.7 / 5)
        self.assertAlmostEqual(m["tasa_perdida"], 3 / 5)
        self.assertAlmostEqual(m["iou_con_ausencias"], (0.9 + 1 + 0 + 0 + 0.8 + 1 + 0 + 0) / 8)

    def test_ausencia_final_no_cuenta_y_sin_ausencias_no_aplica(self) -> None:
        """Sin ocasión de volver no se penaliza la recuperación."""
        final = metricas.resumir([0.9, 1.0], [100, 0], [100, 0], **UMBRALES)
        self.assertIsNone(final["recuperacion"])
        siempre = metricas.resumir([0.9], [100], [100], **UMBRALES)
        self.assertIsNone(siempre["falsa_presencia"])

    def test_bootstrap(self) -> None:
        """Intervalo reproducible que contiene la media; sin intervalo con un solo valor."""
        a = metricas.bootstrap([0.2, 0.4, 0.9], 500, 0.95)
        self.assertEqual(a, metricas.bootstrap([0.2, 0.4, 0.9], 500, 0.95))
        self.assertLessEqual(a["ic"][0], a["media"])
        self.assertGreaterEqual(a["ic"][1], a["media"])
        self.assertIsNone(metricas.bootstrap([0.5], 500, 0.95)["ic"])


class ComparacionesPruebas(unittest.TestCase):
    """Emparejamiento por semilla."""

    @staticmethod
    def _registro(condicion: str, semilla: int, sam2: float, flujo: float) -> dict:
        """Secuencia ficticia con las dos puntuaciones."""
        seguidores = {n: {"iou_con_ausencias": v} for n, v in (("sam2", sam2), ("flujo", flujo))}
        return {"condicion": condicion, "semilla": semilla, "seguidores": seguidores}

    def test_caida_y_ventaja_pareadas(self) -> None:
        """Las diferencias se calculan semilla a semilla, aunque el orden cambie."""
        secuencias = [
            self._registro("movimiento", 1, 0.9, 0.5),
            self._registro("movimiento", 2, 0.7, 0.6),
            self._registro("pequeno", 2, 0.6, 0.1),
            self._registro("pequeno", 1, 0.7, 0.2),
        ]
        c = evaluacion.comparar(secuencias, ["flujo", "sam2"], {"remuestreos": 200, "confianza": 0.95})
        self.assertAlmostEqual(c["caida"]["pequeno"]["media"], ((0.9 - 0.7) + (0.7 - 0.6)) / 2)
        self.assertEqual(c["frente_al_mejor"]["movimiento"]["mejor"], "flujo")
        self.assertAlmostEqual(c["frente_al_mejor"]["movimiento"]["media"], 0.25)

    def test_sin_el_seguidor_estudiado_no_compara(self) -> None:
        """Una evaluación solo de clásicos no inventa comparaciones."""
        self.assertEqual(evaluacion.comparar([], ["flujo"], {"remuestreos": 10, "confianza": 0.95}), {})


class ContornoPruebas(unittest.TestCase):
    """Distancia de contorno y veredictos."""

    def test_distancia(self) -> None:
        """Cero si coinciden, igual al desplazamiento en bordes paralelos y None si falta una."""
        a = np.zeros((60, 60), bool)
        a[10:40, 10:40] = True
        self.assertEqual(metricas.distancia_contorno(a, a), 0.0)
        mayor = np.zeros((60, 60), bool)
        mayor[8:42, 8:42] = True
        self.assertAlmostEqual(metricas.distancia_contorno(mayor, a), 2.0, delta=0.15)
        self.assertIsNone(metricas.distancia_contorno(np.zeros_like(a), a))

    def test_un_pixel_de_error_pesa_igual_pero_el_iou_no(self) -> None:
        """Con un píxel de más, el IoU castiga al objeto pequeño y la distancia no."""
        resultados = []
        for lado in (10, 40):
            verdad = np.zeros((80, 80), bool)
            verdad[20 : 20 + lado, 20 : 20 + lado] = True
            gorda = np.zeros_like(verdad)
            gorda[19 : 21 + lado, 19 : 21 + lado] = True
            resultados.append((metricas.iou(gorda, verdad), metricas.distancia_contorno(gorda, verdad)))
        self.assertLess(resultados[0][0], resultados[1][0] - 0.1)
        self.assertAlmostEqual(resultados[0][1], resultados[1][1], delta=0.15)

    def test_mcnemar_exacto(self) -> None:
        """Casos calculados a mano."""
        self.assertEqual(evaluacion._mcnemar(0, 0), 1.0)
        self.assertAlmostEqual(evaluacion._mcnemar(5, 0), 2 / 32)
        self.assertEqual(evaluacion._mcnemar(3, 3), 1.0)

    def test_veredictos(self) -> None:
        """Sin todas las condiciones no se decide; con ellas se aplican los tres criterios."""
        self.assertEqual(evaluacion.veredictos({}), {"H1": None, "H2": None, "H3": None})
        gana = {"solo_estudiado": 2, "solo_referencia": 0}
        datos = {
            "frente_al_mejor": {c: {"ic": [0.01, 0.2]} for c in guion.CONDICIONES},
            "recuperacion": {c: {"n": 3, "frente": {"flujo": gana}} for c in ("salida", "oculto")},
            "caida": {c: {"media": 0.01, "ic": [0.001, 0.02]} for c in guion.REFERENCIA},
        }
        self.assertEqual(evaluacion.veredictos(datos), {"H1": True, "H2": True, "H3": False})
        datos["frente_al_mejor"]["luz"] = {"ic": [-0.01, 0.2]}
        datos["recuperacion"]["oculto"]["frente"] = {"color": {"solo_estudiado": 0, "solo_referencia": 0}}
        datos["caida"]["pequeno"] = {"media": 0.06, "ic": [0.05, 0.07]}
        self.assertEqual(evaluacion.veredictos(datos), {"H1": False, "H2": False, "H3": True})


class SeguidoresPruebas(unittest.TestCase):
    """Comportamiento básico sobre imágenes dibujadas."""

    def test_color_y_flujo_siguen_un_desplazamiento(self) -> None:
        """Un cuadrado que avanza 4 px por fotograma conserva un IoU alto."""
        for nombre in ("color", "flujo"):
            with self.subTest(nombre):
                seguidor = crear(nombre)
                seguidor.iniciar(*_cuadro(30, 50))
                for paso in range(1, 16):
                    imagen, verdad = _cuadro(30 + 4 * paso, 50 + paso)
                    mascara = seguidor.actualizar(imagen)
                self.assertGreater(metricas.iou(mascara, verdad), 0.75)

    def test_objetivo_desaparecido(self) -> None:
        """Sin objeto, color y flujo devuelven vacío; el estático sigue marcando."""
        fondo = np.full((160, 220, 3), 120, np.uint8)
        for nombre in SEGUIDORES:
            with self.subTest(nombre):
                seguidor = crear(nombre)
                seguidor.iniciar(*_cuadro(30, 50))
                self.assertEqual(seguidor.actualizar(fondo).any(), nombre == "estatico")

    def test_color_recupera_y_flujo_no(self) -> None:
        """Tras desaparecer, el color reencuentra el objeto y el flujo permanece vacío."""
        fondo = np.full((160, 220, 3), 120, np.uint8)
        imagen, verdad = _cuadro(150, 80)
        resultados = {}
        for nombre in ("color", "flujo"):
            seguidor = crear(nombre)
            seguidor.iniciar(*_cuadro(30, 50))
            seguidor.actualizar(fondo)
            seguidor.actualizar(imagen)
            resultados[nombre] = metricas.iou(seguidor.actualizar(imagen), verdad)
        self.assertGreater(resultados["color"], 0.75)
        self.assertEqual(resultados["flujo"], 0.0)

    def test_inicio_invalido(self) -> None:
        """Una máscara vacía no sirve para señalar el objetivo."""
        imagen, mascara = _cuadro(30, 50)
        for nombre in SEGUIDORES:
            with self.assertRaises(ValueError):
                crear(nombre).iniciar(imagen, np.zeros_like(mascara))
        with self.assertRaises(ValueError):
            crear("sam9")


class OrdenesPruebas(unittest.TestCase):
    """Interfaz de órdenes."""

    def test_ayuda_y_limites(self) -> None:
        """``--help`` termina bien y no se puede pedir más semillas que las de desarrollo."""
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as salida:
            main(["--help"])
        self.assertEqual(salida.exception.code, 0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["evaluar", "--secuencias", "999"]), 2)


if __name__ == "__main__":
    unittest.main()
