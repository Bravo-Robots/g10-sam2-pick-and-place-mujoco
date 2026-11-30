"""Material visual: superposición de máscaras, mosaicos y vídeo de una secuencia.

Verde: contorno verdadero. Magenta: máscara estimada. Todo el material es simulación.
"""

from collections.abc import Sequence
from pathlib import Path

import cv2
import numpy as np

from . import escena
from .seguidores import crear

VERDE = (60, 235, 90)
MAGENTA = (235, 50, 200)
OPACIDAD = 0.45


def superponer(imagen: np.ndarray, verdad: np.ndarray, prediccion: np.ndarray, rotulo: str) -> np.ndarray:
    """Dibuja sobre una copia RGB la máscara estimada, el contorno real y un rótulo."""
    salida = imagen.copy()
    salida[prediccion] = ((1 - OPACIDAD) * salida[prediccion] + OPACIDAD * np.array(MAGENTA)).astype(np.uint8)
    contornos, _ = cv2.findContours(verdad.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(salida, contornos, -1, VERDE, 2)
    cv2.rectangle(salida, (0, 0), (salida.shape[1], 26), (20, 20, 20), -1)
    cv2.putText(salida, rotulo, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
    return salida


def _paneles(
    semilla: int, condicion: str, nombres: Sequence[str], config: dict, fotogramas: int | None
) -> list[np.ndarray]:
    """Un panel por fotograma, con un recuadro por seguidor puesto en horizontal."""
    iterador = escena.secuencia(semilla, condicion, config, fotogramas)
    primero = next(iterador)
    seguidores = [crear(nombre) for nombre in nombres]
    for seguidor in seguidores:
        seguidor.iniciar(primero.imagen, primero.mascara)
    paneles = []
    for i, fotograma in enumerate(iterador, start=1):
        recuadros = [
            superponer(
                fotograma.imagen,
                fotograma.mascara,
                seguidor.actualizar(fotograma.imagen),
                f"SIMULACION  {condicion}  {seguidor.nombre}  f{i:03d}",
            )
            for seguidor in seguidores
        ]
        paneles.append(np.hstack(recuadros))
    return paneles


def grabar(
    semilla: int,
    condicion: str,
    nombres: Sequence[str],
    config: dict,
    carpeta: Path,
    fotogramas: int | None = None,
) -> list[Path]:
    """Escribe un vídeo MP4 y un mosaico PNG con cinco momentos de la secuencia.

    Returns:
        Rutas escritas.

    Raises:
        RuntimeError: si OpenCV no puede abrir el codificador o escribir la imagen.
    """
    paneles = _paneles(semilla, condicion, nombres, config, fotogramas)
    carpeta.mkdir(parents=True, exist_ok=True)
    base = carpeta / f"{condicion}-{semilla}"
    video, mosaico = base.with_suffix(".mp4"), base.with_suffix(".png")

    alto, ancho = paneles[0].shape[:2]
    escritor = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), config["secuencia"]["fps"], (ancho, alto))
    if not escritor.isOpened():
        raise RuntimeError(f"No se puede crear {video}")
    try:
        for panel in paneles:
            escritor.write(cv2.cvtColor(panel, cv2.COLOR_RGB2BGR))
    finally:
        escritor.release()

    momentos = np.linspace(0, len(paneles) - 1, 5).round().astype(int)
    hoja = np.vstack([paneles[i] for i in momentos])
    hoja = cv2.resize(hoja, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    # imencode + write_bytes admite rutas con caracteres no ASCII, a diferencia de imwrite en Windows.
    correcto, datos = cv2.imencode(".png", cv2.cvtColor(hoja, cv2.COLOR_RGB2BGR))
    if not correcto:
        raise RuntimeError(f"No se puede codificar {mosaico}")
    mosaico.write_bytes(datos.tobytes())
    return [video, mosaico]
