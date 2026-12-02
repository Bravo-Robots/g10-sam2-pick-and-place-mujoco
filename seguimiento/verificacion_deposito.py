"""Comprueba la posición de la máscara al despejarse la cámara cenital."""

import numpy as np

from .correccion import pixeles_del_tono, regiones_por_area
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


class VerificadorDeposito:
    """Confirma que aparece una pieza estable en el destino tras el ciclo."""

    def __init__(self, celda: Celda, inicial: np.ndarray, tono: int, area: int) -> None:
        """Guarda el aspecto de la bancada con el brazo aparcado antes del ciclo."""
        self.celda = celda
        self.area = area
        self.tono = tono
        self.inicial = pixeles_del_tono(inicial, tono)
        self.anterior: np.ndarray | None = None

    def comprobar(self, imagen: np.ndarray, seguimiento: np.ndarray) -> tuple[dict, np.ndarray]:
        """Combina el seguimiento y el cambio en B durante dos vistas consecutivas."""
        seguidor = verificar_deposito(self.celda, seguimiento, self.area)
        candidatas = []
        for mascara in regiones_por_area(pixeles_del_tono(imagen, self.tono), self.area, proporcion_minima=0.60):
            resultado = verificar_deposito(self.celda, mascara, self.area)
            if resultado["estado"] == "confirmado" and np.count_nonzero(mascara & self.inicial) <= 0.20 * mascara.sum():
                candidatas.append((mascara, resultado))

        if len(candidatas) != 1:
            self.anterior = None
            if seguidor["estado"] == "confirmado":
                seguidor = {"estado": "cambio_no_confirmado"}
            return seguidor, seguimiento

        mascara, resultado = candidatas[0]
        estable = self.anterior is not None and _solape(self.anterior, mascara) >= 0.70
        self.anterior = mascara
        if not estable:
            return {"estado": "cambio_no_confirmado"}, seguimiento
        if seguidor["estado"] == "confirmado" and _solape(seguimiento, mascara) >= 0.50:
            return seguidor | {"metodo": "sam2"}, seguimiento
        return resultado | {"metodo": "cambio_rgb", "estado_seguimiento": seguidor["estado"]}, mascara


def _solape(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.count_nonzero(a & b) / max(np.count_nonzero(a | b), 1))
