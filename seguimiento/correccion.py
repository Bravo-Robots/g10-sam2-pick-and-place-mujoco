"""Proyección y comprobaciones de la segunda observación de la pieza."""

from collections.abc import Iterator

import cv2
import numpy as np

from .manipulacion import Celda


class ObservacionInvalida(ValueError):
    """La segunda imagen no permite actualizar la consigna con fiabilidad."""


def proyectar(celda: Celda, mascara: np.ndarray) -> np.ndarray:
    """Proyecta el centro visual si cae dentro del rectángulo de recogida."""
    filas, columnas = np.nonzero(mascara)
    if not 750 <= len(filas) <= 4600:
        raise ObservacionInvalida("Marca el centro de una de las dos piezas.")
    punto = celda.pixel_a_banco(float(columnas.mean()), float(filas.mean()))
    if not (0.045 <= punto[0] <= 0.115 and -0.02 <= punto[1] <= 0.107):
        raise ObservacionInvalida("La selección queda fuera de la zona de recogida.")
    return punto


def comprobar_correccion(
    celda: Celda, mascara: np.ndarray, inicial: np.ndarray, area_inicial: int
) -> tuple[np.ndarray, float]:
    """Valida área, zona y distancia antes de usar la observación como consigna."""
    proporcion = np.count_nonzero(mascara) / area_inicial
    if not 0.60 <= proporcion <= 1.50:
        raise ObservacionInvalida("La pieza no se distingue con suficiente claridad. Vuelve a seleccionarla.")
    try:
        punto = proyectar(celda, mascara)
    except ObservacionInvalida as error:
        raise ObservacionInvalida("No se pudo confirmar la pieza en la zona de recogida.") from error
    distancia_mm = float(np.linalg.norm(punto - inicial) * 1000)
    if distancia_mm > 30:
        raise ObservacionInvalida("La pieza detectada está demasiado lejos del clic inicial.")
    return punto, distancia_mm


def tono_visible(imagen: np.ndarray, mascara: np.ndarray) -> int | None:
    """Estima el tono de una región con cromaticidad suficiente."""
    hsv = cv2.cvtColor(imagen, cv2.COLOR_RGB2HSV)
    cromatica = mascara & (hsv[..., 1] >= 75) & (hsv[..., 2] >= 40)
    if np.count_nonzero(cromatica) < 0.45 * np.count_nonzero(mascara) or not cromatica.any():
        return None
    histograma = np.bincount(hsv[..., 0][cromatica], minlength=180)
    return int(np.argmax(histograma))


def _diferencia_tono(izquierda: np.ndarray | int, derecha: int) -> np.ndarray:
    return np.abs(((np.asarray(izquierda, dtype=int) - derecha + 90) % 180) - 90)


def coincide_tono(imagen: np.ndarray, mascara: np.ndarray, inicial: int | None) -> bool:
    """Compara la apariencia antes de reutilizar una máscara tras perder visibilidad."""
    actual = tono_visible(imagen, mascara)
    return inicial is not None and actual is not None and bool(_diferencia_tono(actual, inicial) <= 12)


def pixeles_del_tono(imagen: np.ndarray, tono: int) -> np.ndarray:
    """Aísla píxeles de apariencia compatible con la selección."""
    hsv = cv2.cvtColor(imagen, cv2.COLOR_RGB2HSV)
    return (_diferencia_tono(hsv[..., 0], tono) <= 12) & (hsv[..., 1] >= 75) & (hsv[..., 2] >= 40)


def regiones_por_area(candidatos: np.ndarray, area: int, proporcion_minima: float = 0.5) -> Iterator[np.ndarray]:
    """Entrega componentes conexas de tamaño compatible con la pieza."""
    _, regiones, estadistica, _ = cv2.connectedComponentsWithStats(candidatos.astype("uint8"))
    for i, tamano in enumerate(estadistica[1:, cv2.CC_STAT_AREA], start=1):
        if proporcion_minima * area <= tamano <= 1.5 * area:
            yield regiones == i


def _regiones(
    celda: Celda, imagen: np.ndarray, tono: int, area: int, excluir: np.ndarray | None = None
) -> list[np.ndarray]:
    candidatos = pixeles_del_tono(imagen, tono)
    if excluir is not None:
        vecinos = cv2.dilate(excluir.astype("uint8"), np.ones((5, 5), "uint8")).astype(bool)
        candidatos &= ~vecinos
    resultados = []
    for mascara in regiones_por_area(candidatos, area):
        try:
            proyectar(celda, mascara)
        except ObservacionInvalida:
            continue
        resultados.append(mascara)
    return resultados


def hay_gemelo(celda: Celda, imagen: np.ndarray, mascara: np.ndarray, tono: int | None) -> bool:
    """Busca una segunda región parecida dentro de la zona de recogida."""
    return tono is None or bool(_regiones(celda, imagen, tono, int(mascara.sum()), excluir=mascara))


def clic_recuperacion(celda: Celda, imagen: np.ndarray, tono: int | None, area: int) -> tuple[int, int]:
    """Entrega un punto interior si hay un solo candidato por apariencia en la bancada."""
    regiones = [] if tono is None else _regiones(celda, imagen, tono, area)
    if len(regiones) != 1:
        raise ObservacionInvalida("La cámara no distingue una única pieza. Confírmala con otro clic.")
    y, x = np.nonzero(regiones[0])
    centro = np.argmin((x - x.mean()) ** 2 + (y - y.mean()) ** 2)
    return int(x[centro]), int(y[centro])
