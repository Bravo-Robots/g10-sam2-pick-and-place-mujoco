"""SAM 2.1 como seguidor causal: recibe los fotogramas de uno en uno.

El predictor de vídeo oficial carga el vídeo entero antes de empezar. Aquí se mantiene su
estado, pero solo se le entrega el fotograma actual: ``num_frames`` crece con la secuencia
y se propaga exactamente un fotograma cada vez, así que no puede usar el futuro.
``tests/test_sam2.py`` comprueba que las máscaras coinciden con las del modo oficial.

Depende de partes internas del estado del predictor (``images`` y ``num_frames``), por
eso el commit de SAM 2 queda fijado en ``requirements-sam2.txt``.

Este módulo importa PyTorch: solo se carga cuando se pide el seguidor ``sam2``.
"""

import contextlib
import functools
import hashlib
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sam2 import sam2_video_predictor
from sam2.build_sam import build_sam2_video_predictor

from .config import cargar
from .seguidores import Seguidor, comprobar_inicio

RAIZ = Path(__file__).resolve().parent.parent
# Normalización de ImageNet, la misma que aplica el cargador oficial de SAM 2.
MEDIA = (0.485, 0.456, 0.406)
DESVIACION = (0.229, 0.224, 0.225)
OBJETO = 1  # identificador del único objeto seguido

# La barra de progreso oficial escribiría una línea por fotograma.
sam2_video_predictor.tqdm = lambda iterable, **_: iterable


def preprocesar(imagen: np.ndarray, lado: int) -> torch.Tensor:
    """Replica el cargador oficial: reescala con PIL, pasa a [0, 1] y normaliza.

    Args:
        imagen: RGB uint8 (alto, ancho, 3).
        lado: tamaño de entrada del modelo.

    Returns:
        Tensor float32 (3, lado, lado) en CPU.
    """
    reducida = np.array(Image.fromarray(imagen).resize((lado, lado))) / 255.0
    tensor = torch.from_numpy(reducida).permute(2, 0, 1).float()
    return (tensor - torch.tensor(MEDIA)[:, None, None]) / torch.tensor(DESVIACION)[:, None, None]


@functools.lru_cache(maxsize=1)
def _modelo(configuracion: str, pesos: str, suma: str, dispositivo: str) -> sam2_video_predictor.SAM2VideoPredictor:
    """Carga el modelo una sola vez, comprobando antes el fichero de pesos.

    Raises:
        FileNotFoundError: si faltan los pesos.
        ValueError: si su SHA-256 no es el anotado.
        RuntimeError: si se pide CUDA y no está disponible.
    """
    ruta = RAIZ / pesos
    if not ruta.is_file():
        raise FileNotFoundError(f"Faltan los pesos en {ruta}; ver docs/modelos-y-datos.md")
    with ruta.open("rb") as fichero:
        calculada = hashlib.file_digest(fichero, "sha256").hexdigest()
    if calculada != suma:
        raise ValueError(f"SHA-256 inesperado para {ruta}: {calculada}")
    if dispositivo == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA no está disponible; cambia sam2.dispositivo a 'cpu' en la configuración")
    modelo = build_sam2_video_predictor(configuracion, str(ruta), device=dispositivo)
    # El relleno de huecos necesita una extensión compilada que no se construye en Windows.
    modelo.fill_hole_area = 0
    return modelo


class _Estado:
    """Estado de inferencia de un solo objeto alimentado fotograma a fotograma."""

    def __init__(self, modelo: sam2_video_predictor.SAM2VideoPredictor, alto: int, ancho: int) -> None:
        """Crea las mismas entradas que ``init_state``, sin vídeo cargado."""
        dispositivo = modelo.device
        self.datos = {
            "images": {},
            "num_frames": 0,
            "offload_video_to_cpu": False,
            "offload_state_to_cpu": False,
            "video_height": alto,
            "video_width": ancho,
            "device": dispositivo,
            "storage_device": dispositivo,
            "point_inputs_per_obj": {},
            "mask_inputs_per_obj": {},
            "cached_features": {},
            "constants": {},
            "obj_id_to_idx": {},
            "obj_idx_to_id": {},
            "obj_ids": [],
            "output_dict_per_obj": {},
            "temp_output_dict_per_obj": {},
            "frames_tracked_per_obj": {},
        }
        self._minimo = modelo.max_obj_ptrs_in_encoder

    def anadir(self, indice: int, tensor: torch.Tensor) -> None:
        """Entrega el fotograma ``indice`` y descarta el anterior."""
        self.datos["images"] = {indice: tensor.to(self.datos["device"])}
        # El modelo limita los punteros de memoria a min(num_frames, máximo): con este suelo
        # los primeros fotogramas se codifican igual que en un vídeo largo.
        self.datos["num_frames"] = max(indice + 1, self._minimo)


class Sam2(Seguidor):
    """SAM 2.1 iniciado con la misma máscara que las referencias clásicas."""

    nombre = "sam2"

    def __init__(self, ajustes: dict | None = None) -> None:
        """Carga el modelo indicado en la sección ``sam2`` de la configuración."""
        ajustes = ajustes or cargar()["sam2"]
        self._modelo = _modelo(ajustes["configuracion"], ajustes["pesos"], ajustes["sha256"], ajustes["dispositivo"])

    @contextlib.contextmanager
    def _contexto(self) -> Iterator[None]:
        """Inferencia sin gradientes y, en GPU, con la precisión mixta del ejemplo oficial."""
        en_gpu = self._modelo.device.type == "cuda"
        precision = torch.autocast("cuda", dtype=torch.bfloat16) if en_gpu else contextlib.nullcontext()
        with torch.inference_mode(), precision:
            yield

    def iniciar(self, imagen: np.ndarray, mascara: np.ndarray) -> None:
        """Registra la máscara del primer fotograma como condicionamiento."""
        comprobar_inicio(imagen, mascara)
        self._estado = _Estado(self._modelo, *imagen.shape[:2])
        self._indice = 0
        with self._contexto():
            self._estado.anadir(0, preprocesar(imagen, self._modelo.image_size))
            self._modelo.add_new_mask(self._estado.datos, 0, OBJETO, mascara.astype(bool))
            self._propagar()

    def actualizar(self, imagen: np.ndarray) -> np.ndarray:
        """Segmenta el fotograma siguiente usando solo la memoria de los anteriores."""
        self._indice += 1
        with self._contexto():
            self._estado.anadir(self._indice, preprocesar(imagen, self._modelo.image_size))
            return self._propagar()

    def _propagar(self) -> np.ndarray:
        """Propaga exactamente el fotograma actual y devuelve su máscara en CPU."""
        pasos = self._modelo.propagate_in_video(
            self._estado.datos, start_frame_idx=self._indice, max_frame_num_to_track=0
        )
        ((indice, _, logits),) = list(pasos)
        if indice != self._indice:
            raise RuntimeError(f"SAM 2 devolvió el fotograma {indice} en lugar del {self._indice}")
        return (logits[0, 0] > 0).cpu().numpy()

    @staticmethod
    def informe() -> dict:
        """Versiones y memoria máxima reservada por PyTorch desde que arrancó el proceso."""
        datos = {"torch": torch.__version__}
        if torch.cuda.is_available():
            datos["gpu"] = torch.cuda.get_device_name()
            datos["memoria_maxima_mib"] = round(torch.cuda.max_memory_allocated() / 2**20)
        return datos
