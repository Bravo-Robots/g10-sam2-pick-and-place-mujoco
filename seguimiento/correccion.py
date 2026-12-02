"""Proyección y comprobaciones de la segunda observación de la pieza."""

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
