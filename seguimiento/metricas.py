"""Métricas de seguimiento definidas en ``docs/protocolo.md``."""

from collections.abc import Sequence

import numpy as np


def iou(prediccion: np.ndarray, verdad: np.ndarray) -> float:
    """Intersección sobre unión de dos máscaras; vale 1 si las dos están vacías."""
    if prediccion.shape != verdad.shape:
        raise ValueError("Las máscaras deben tener el mismo tamaño")
    union = int(np.logical_or(prediccion, verdad).sum())
    if union == 0:
        return 1.0
    return int(np.logical_and(prediccion, verdad).sum()) / union


def _ausencias(visible: np.ndarray) -> list[tuple[int, int]]:
    """Tramos ausentes como parejas [inicio, fin)."""
    cambios = np.diff(np.concatenate(([False], ~visible, [False])).astype(int))
    return list(zip(np.flatnonzero(cambios == 1).tolist(), np.flatnonzero(cambios == -1).tolist(), strict=True))


def resumir(
    ious: Sequence[float],
    area_verdad: Sequence[int],
    area_prediccion: Sequence[int],
    area_minima: int,
    iou_perdida: float,
    iou_recuperado: float,
) -> dict:
    """Resume una secuencia, sin incluir el fotograma de inicio.

    Args:
        ious: IoU por fotograma entre predicción y verdad.
        area_verdad: píxeles visibles reales por fotograma.
        area_prediccion: píxeles marcados por el seguidor.
        area_minima: área por debajo de la cual no hay objetivo.
        iou_perdida: umbral de pérdida en fotogramas visibles.
        iou_recuperado: IoU exigido para dar por recuperado el objetivo.

    Returns:
        Diccionario con las métricas; las que no aplican valen ``None``. Las ausencias
        que duran hasta el final no cuentan para la recuperación, porque no hay ocasión.

    Raises:
        ValueError: si las series están vacías o no tienen la misma longitud.
    """
    valores = np.asarray(ious, float)
    verdad = np.asarray(area_verdad)
    prediccion = np.asarray(area_prediccion)
    if valores.size == 0 or not valores.shape == verdad.shape == prediccion.shape:
        raise ValueError("Las series deben tener la misma longitud y no estar vacías")
    visible = verdad >= area_minima
    marca = prediccion >= area_minima
    con_ausencias = np.where(visible, valores, (~marca).astype(float))

    episodios = [(i, f) for i, f in _ausencias(visible) if f < visible.size]
    demoras = []
    for _, fin in episodios:
        siguiente = np.flatnonzero(~visible[fin:])
        limite = fin + int(siguiente[0]) if siguiente.size else visible.size
        aciertos = np.flatnonzero(valores[fin:limite] >= iou_recuperado)
        if aciertos.size:
            demoras.append(int(aciertos[0]))

    return {
        "fotogramas": int(valores.size),
        "visibles": int(visible.sum()),
        "ausentes": int((~visible).sum()),
        "iou_visible": float(valores[visible].mean()) if visible.any() else None,
        "tasa_perdida": float((valores[visible] < iou_perdida).mean()) if visible.any() else None,
        "falsa_presencia": float(marca[~visible].mean()) if (~visible).any() else None,
        "iou_con_ausencias": float(con_ausencias.mean()),
        "ausencias_recuperables": len(episodios),
        "recuperacion": len(demoras) / len(episodios) if episodios else None,
        "fotogramas_hasta_recuperar": float(np.median(demoras)) if demoras else None,
    }


def bootstrap(valores: Sequence[float], remuestreos: int, confianza: float, semilla: int = 0) -> dict:
    """Media e intervalo percentil remuestreando secuencias.

    Args:
        valores: un número por secuencia.
        remuestreos: número de réplicas.
        confianza: nivel del intervalo, entre 0 y 1.
        semilla: fija el remuestreo para que el informe sea reproducible.

    Returns:
        ``n``, ``media`` e ``ic`` (``None`` con menos de 2 valores).
    """
    datos = np.asarray(valores, float)
    if datos.size == 0:
        return {"n": 0, "media": None, "ic": None}
    intervalo = None
    if datos.size > 1:
        rng = np.random.default_rng(semilla)
        medias = datos[rng.integers(datos.size, size=(remuestreos, datos.size))].mean(axis=1)
        cola = (1 - confianza) / 2
        intervalo = [float(v) for v in np.quantile(medias, [cola, 1 - cola])]
    return {"n": int(datos.size), "media": float(datos.mean()), "ic": intervalo}
