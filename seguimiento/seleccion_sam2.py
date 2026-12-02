"""Entrada por clic para la demostración, con el adaptador causal del estudio."""

import numpy as np
import torch

from .config import cargar
from .seguidor_sam2 import OBJETO, Sam2, _Estado, preprocesar


class SeleccionSam2(Sam2):
    """Segmenta un clic positivo y conserva la identidad en los fotogramas siguientes."""

    def __init__(self, dispositivo: str) -> None:
        """Carga los pesos verificados por el adaptador original."""
        if dispositivo == "cpu":
            torch.set_num_threads(4)
        super().__init__(cargar()["sam2"] | {"dispositivo": dispositivo})

    def seleccionar(self, imagen: np.ndarray, x: int, y: int) -> np.ndarray:
        """Condiciona SAM 2 con un clic dado en píxeles de la imagen original."""
        self._estado = _Estado(self._modelo, *imagen.shape[:2])
        self._indice = 0
        with self._contexto():
            self._estado.anadir(0, preprocesar(imagen, self._modelo.image_size))
            self._modelo.add_new_points_or_box(
                self._estado.datos,
                frame_idx=0,
                obj_id=OBJETO,
                points=np.array([[x, y]], dtype=np.float32),
                labels=np.array([1], dtype=np.int32),
            )
            return self._propagar()
