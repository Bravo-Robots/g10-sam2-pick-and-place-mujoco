"""Seguidores de máscara con una interfaz común.

Un seguidor se inicia con la primera imagen y la máscara del objetivo y después recibe
imágenes en orden. Devuelve en cada una una máscara booleana; vacía significa «no veo
el objetivo». SAM 2.1 está en :mod:`seguimiento.seguidor_sam2`, que se importa solo al
pedirlo porque necesita PyTorch.
"""

from abc import ABC, abstractmethod

import cv2
import numpy as np

# Color (CamShift)
BINES_TONO, BINES_SATURACION = 30, 16
SATURACION_MINIMA = 60  # descarta grises, cuyo tono es ruido
UMBRAL_PROYECCION = 50  # valor mínimo (0–255) de la retroproyección para marcar un píxel
ITERACIONES_CAMSHIFT = 15
DENSIDAD_MINIMA = 0.2  # fracción de la ventana que debe tener el color buscado
VENTANA_MINIMA = 4  # píxeles de lado
APERTURA = 3  # lado del elemento morfológico que limpia motas sueltas

# Flujo óptico
PUNTOS_MAXIMOS = 200
CALIDAD_PUNTO = 0.005
DISTANCIA_PUNTOS = 3
PUNTOS_MINIMOS = 6  # por debajo, la semejanza ajustada no es fiable
ERROR_IDA_VUELTA = 1.0  # píxeles; filtra puntos que no regresan a su origen
VENTANA_FLUJO = (21, 21)
NIVELES_FLUJO = 3


class Seguidor(ABC):
    """Interfaz común de los seguidores."""

    nombre: str

    @staticmethod
    def informe() -> dict:
        """Datos del equipo o del modelo que conviene guardar junto a los resultados."""
        return {}

    @abstractmethod
    def iniciar(self, imagen: np.ndarray, mascara: np.ndarray) -> None:
        """Aprende el objetivo.

        Args:
            imagen: primera imagen, RGB uint8.
            mascara: máscara booleana del objetivo en esa imagen.

        Raises:
            ValueError: si la máscara está vacía o no coincide con la imagen.
        """

    @abstractmethod
    def actualizar(self, imagen: np.ndarray) -> np.ndarray:
        """Devuelve la máscara booleana estimada en la imagen siguiente."""


def comprobar_inicio(imagen: np.ndarray, mascara: np.ndarray) -> None:
    """Valida los datos de inicio comunes a todos los seguidores."""
    if mascara.shape != imagen.shape[:2]:
        raise ValueError("La máscara y la imagen deben tener el mismo tamaño")
    if not mascara.any():
        raise ValueError("La máscara inicial no puede estar vacía")


class Estatico(Seguidor):
    """Repite la máscara inicial. Marca el suelo que cualquier seguidor debe superar."""

    nombre = "estatico"

    def iniciar(self, imagen: np.ndarray, mascara: np.ndarray) -> None:
        """Memoriza la máscara."""
        comprobar_inicio(imagen, mascara)
        self._mascara = mascara.astype(bool).copy()

    def actualizar(self, imagen: np.ndarray) -> np.ndarray:
        """Devuelve la máscara memorizada sin mirar la imagen."""
        return self._mascara.copy()


class Color(Seguidor):
    """Retroproyección de un histograma de tono y saturación, seguida con CamShift.

    Si la ventana deja de contener el color, busca el mayor blob en toda la imagen; eso
    le permite recuperar el objetivo, y también equivocarse con otro igual.
    """

    nombre = "color"

    def iniciar(self, imagen: np.ndarray, mascara: np.ndarray) -> None:
        """Calcula el histograma de los píxeles saturados del objetivo."""
        comprobar_inicio(imagen, mascara)
        hsv = cv2.cvtColor(imagen, cv2.COLOR_RGB2HSV)
        util = (mascara & (hsv[..., 1] >= SATURACION_MINIMA)).astype(np.uint8)
        if not util.any():
            util = mascara.astype(np.uint8)
        self._histograma = cv2.calcHist([hsv], [0, 1], util, [BINES_TONO, BINES_SATURACION], [0, 180, 0, 256])
        cv2.normalize(self._histograma, self._histograma, 0, 255, cv2.NORM_MINMAX)
        self._area_inicial = int(mascara.sum())
        self._ventana: tuple[int, int, int, int] | None = cv2.boundingRect(mascara.astype(np.uint8))

    def _proyectar(self, imagen: np.ndarray) -> np.ndarray:
        """Mapa binario (uint8) de píxeles con el color del objetivo."""
        hsv = cv2.cvtColor(imagen, cv2.COLOR_RGB2HSV)
        proyeccion = cv2.calcBackProject([hsv], [0, 1], self._histograma, [0, 180, 0, 256], 1)
        binario = ((proyeccion >= UMBRAL_PROYECCION) & (hsv[..., 1] >= SATURACION_MINIMA)).astype(np.uint8)
        return cv2.morphologyEx(binario, cv2.MORPH_OPEN, np.ones((APERTURA, APERTURA), np.uint8))

    def actualizar(self, imagen: np.ndarray) -> np.ndarray:
        """Desplaza la ventana y devuelve los píxeles del color dentro de ella."""
        binario = self._proyectar(imagen)
        vacia = np.zeros(binario.shape, bool)
        if self._ventana is None:
            self._ventana = self._buscar(binario)
            if self._ventana is None:
                return vacia
        criterio = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, ITERACIONES_CAMSHIFT, 1)
        _, ventana = cv2.CamShift(binario * 255, self._ventana, criterio)
        x, y, ancho, alto = ventana
        dentro = binario[y : y + alto, x : x + ancho]
        if min(ancho, alto) < VENTANA_MINIMA or dentro.size == 0 or dentro.mean() < DENSIDAD_MINIMA:
            self._ventana = None
            return vacia
        self._ventana = ventana
        mascara = vacia.copy()
        mascara[y : y + alto, x : x + ancho] = dentro.astype(bool)
        return mascara

    def _buscar(self, binario: np.ndarray) -> tuple[int, int, int, int] | None:
        """Ventana del mayor blob de la imagen, si es comparable al objetivo inicial."""
        total, _, estadisticas, _ = cv2.connectedComponentsWithStats(binario)
        if total <= 1:
            return None
        mayor = 1 + int(np.argmax(estadisticas[1:, cv2.CC_STAT_AREA]))
        # Exige una décima parte del área inicial para no engancharse a motas.
        if estadisticas[mayor, cv2.CC_STAT_AREA] < max(self._area_inicial // 10, VENTANA_MINIMA**2):
            return None
        return tuple(int(v) for v in estadisticas[mayor, :4])


class Flujo(Seguidor):
    """Sigue puntos del objetivo con Lucas–Kanade y mueve la máscara con ellos.

    Estima una semejanza (traslación, giro y escala) con RANSAC. Cuando quedan pocos
    puntos declara el objetivo perdido y no intenta recuperarlo: es la limitación
    conocida del método y se mide como tal.
    """

    nombre = "flujo"

    def iniciar(self, imagen: np.ndarray, mascara: np.ndarray) -> None:
        """Elige esquinas dentro de la máscara."""
        comprobar_inicio(imagen, mascara)
        self._gris = cv2.cvtColor(imagen, cv2.COLOR_RGB2GRAY)
        self._mascara = mascara.astype(np.uint8)
        self._puntos = self._elegir(self._gris, self._mascara)

    @staticmethod
    def _elegir(gris: np.ndarray, mascara: np.ndarray) -> np.ndarray:
        """Esquinas (n, 1, 2) dentro de la máscara; puede devolver un conjunto vacío."""
        puntos = cv2.goodFeaturesToTrack(gris, PUNTOS_MAXIMOS, CALIDAD_PUNTO, DISTANCIA_PUNTOS, mask=mascara * 255)
        return np.empty((0, 1, 2), np.float32) if puntos is None else puntos

    def actualizar(self, imagen: np.ndarray) -> np.ndarray:
        """Propaga puntos y máscara a la imagen nueva."""
        gris = cv2.cvtColor(imagen, cv2.COLOR_RGB2GRAY)
        mascara = self._propagar(gris)
        self._gris = gris
        if mascara is None:
            self._puntos = np.empty((0, 1, 2), np.float32)
            return np.zeros(gris.shape, bool)
        self._mascara = mascara
        return mascara.astype(bool)

    def _propagar(self, gris: np.ndarray) -> np.ndarray | None:
        """Máscara trasladada a ``gris``, o ``None`` si el seguimiento deja de ser fiable."""
        if len(self._puntos) < PUNTOS_MINIMOS:
            return None
        parametros = {"winSize": VENTANA_FLUJO, "maxLevel": NIVELES_FLUJO}
        nuevos, bien, _ = cv2.calcOpticalFlowPyrLK(self._gris, gris, self._puntos, None, **parametros)
        vuelta, bien_vuelta, _ = cv2.calcOpticalFlowPyrLK(gris, self._gris, nuevos, None, **parametros)
        error = np.linalg.norm((vuelta - self._puntos).reshape(-1, 2), axis=1)
        fiables = (bien.ravel() == 1) & (bien_vuelta.ravel() == 1) & (error <= ERROR_IDA_VUELTA)
        if fiables.sum() < PUNTOS_MINIMOS:
            return None
        matriz, interiores = cv2.estimateAffinePartial2D(self._puntos[fiables], nuevos[fiables])
        if matriz is None or interiores.sum() < PUNTOS_MINIMOS:
            return None
        alto, ancho = gris.shape
        mascara = cv2.warpAffine(self._mascara, matriz, (ancho, alto), flags=cv2.INTER_NEAREST)
        if not mascara.any():
            return None
        supervivientes = nuevos[fiables][interiores.ravel() == 1]
        # Reponer puntos cuando escasean evita que el seguimiento se apague en secuencias largas.
        if len(supervivientes) < PUNTOS_MAXIMOS // 4:
            repuestos = self._elegir(gris, mascara)
            if len(repuestos) > len(supervivientes):
                supervivientes = repuestos
        self._puntos = supervivientes.reshape(-1, 1, 2).astype(np.float32)
        return mascara


SEGUIDORES: dict[str, type[Seguidor]] = {clase.nombre: clase for clase in (Estatico, Color, Flujo)}


# Todos los nombres admitidos. ``sam2`` queda fuera de SEGUIDORES, que no necesita PyTorch.
DISPONIBLES = (*SEGUIDORES, "sam2")


def crear(nombre: str) -> Seguidor:
    """Construye un seguidor por su nombre.

    Raises:
        ValueError: si no existe.
        ImportError: si se pide ``sam2`` sin tener instaladas sus dependencias.
    """
    if nombre == "sam2":
        from .seguidor_sam2 import Sam2

        return Sam2()
    if nombre not in SEGUIDORES:
        raise ValueError(f"Seguidor desconocido: {nombre}. Disponibles: {', '.join(DISPONIBLES)}")
    return SEGUIDORES[nombre]()
