"""Comprueba la posición de la máscara al despejarse la cámara cenital."""

import numpy as np

from .manipulacion import DESTINO, Celda


def verificar_deposito(celda: Celda, mascara: np.ndarray, area_inicial: int) -> dict:
    """Evalúa la máscara seguida en B usando únicamente la imagen y la calibración."""
    filas, columnas = np.nonzero(mascara)
    if area_inicial <= 0 or not 0.60 * area_inicial <= len(filas) <= 1.50 * area_inicial:
        return {"estado": "mascara_insuficiente"}
    centro = celda.pixel_a_banco(float(columnas.mean()), float(filas.mean()))
    distancia = float(np.linalg.norm(centro - DESTINO) * 1000)
    return {
        "estado": "confirmado" if distancia <= 12 else "fuera_de_destino",
        "xy_mm": (centro * 1000).round(2).tolist(),
        "error_mm": round(distancia, 2),
    }
