"""Pruebas de SAM 2.1. Se omiten si faltan PyTorch, SAM 2, los pesos o la GPU configurada."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

import numpy as np

from seguimiento import escena, metricas
from seguimiento.config import cargar, semillas
from seguimiento.seguidores import crear

RAIZ = Path(__file__).resolve().parent.parent
# Por encima de 16 fotogramas el modo oficial usa el mismo número de punteros de memoria.
FOTOGRAMAS = 24


def _motivo_de_omision() -> str | None:
    """Razón por la que no se puede ejecutar SAM 2 aquí, o ``None``."""
    if not all(importlib.util.find_spec(modulo) for modulo in ("torch", "sam2")):
        return "PyTorch o SAM 2 no están instalados"
    ajustes = cargar()["sam2"]
    if not (RAIZ / ajustes["pesos"]).is_file():
        return "faltan los pesos"
    import torch

    if ajustes["dispositivo"] == "cuda" and not torch.cuda.is_available():
        return "CUDA no disponible"
    return None


MOTIVO = _motivo_de_omision()


@unittest.skipIf(MOTIVO is not None, MOTIVO or "")
class Sam2Pruebas(unittest.TestCase):
    """El adaptador causal frente al predictor oficial."""

    @classmethod
    def setUpClass(cls) -> None:
        """Renderiza una secuencia y la guarda en JPEG, el formato del modo oficial."""
        from PIL import Image  # solo se instala con las dependencias de SAM 2

        config = cargar()
        cls.carpeta = tempfile.TemporaryDirectory()
        cls.verdad, cls.imagenes = [], []
        secuencia = escena.secuencia(semillas(config)[0], "movimiento", config, FOTOGRAMAS)
        for i, fotograma in enumerate(secuencia):
            ruta = Path(cls.carpeta.name) / f"{i:05d}.jpg"
            Image.fromarray(fotograma.imagen).save(ruta, quality=95)
            # Los dos modos reciben exactamente los píxeles decodificados del mismo fichero.
            cls.imagenes.append(np.array(Image.open(ruta).convert("RGB")))
            cls.verdad.append(fotograma.mascara)
        cls.seguidor = crear("sam2")
        cls.seguidor.iniciar(cls.imagenes[0], cls.verdad[0])
        cls.causal = [cls.seguidor.actualizar(imagen) for imagen in cls.imagenes[1:]]

    @classmethod
    def tearDownClass(cls) -> None:
        """Borra los ficheros temporales."""
        cls.carpeta.cleanup()

    def test_coincide_con_el_modo_oficial(self) -> None:
        """Fotograma a fotograma se obtienen las mismas máscaras que cargando el vídeo entero."""
        modelo = self.seguidor._modelo
        with self.seguidor._contexto():
            estado = modelo.init_state(self.carpeta.name)
            modelo.add_new_mask(estado, 0, 1, self.verdad[0])
            oficial = {i: (logits[0, 0] > 0).cpu().numpy() for i, _, logits in modelo.propagate_in_video(estado)}
        for i, mascara in enumerate(self.causal, start=1):
            self.assertGreater(metricas.iou(mascara, oficial[i]), 0.99, f"fotograma {i}")

    def test_sigue_el_objetivo(self) -> None:
        """Con movimiento rápido conserva la mayor parte de la máscara."""
        ious = [metricas.iou(p, v) for p, v in zip(self.causal, self.verdad[1:], strict=True)]
        self.assertGreater(float(np.mean(ious)), 0.8)

    def test_reiniciar_olvida_la_secuencia_anterior(self) -> None:
        """Un segundo inicio reproduce las mismas primeras máscaras."""
        self.seguidor.iniciar(self.imagenes[0], self.verdad[0])
        for esperada, imagen in zip(self.causal[:4], self.imagenes[1:5], strict=True):
            self.assertGreater(metricas.iou(self.seguidor.actualizar(imagen), esperada), 0.99)


if __name__ == "__main__":
    unittest.main()
