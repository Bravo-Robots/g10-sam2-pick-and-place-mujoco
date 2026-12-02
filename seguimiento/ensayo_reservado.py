"""Compara la revisión única y la recuperación visual en el protocolo reservado."""

import argparse
import os
import platform
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import cv2
import mujoco as mj
import numpy as np

from .demo import Demo
from .ensayo_celda import _csv
from .ensayo_correccion import PUNTOS
from .manipulacion import MODELOS, PIEZAS, puntuar_ciclo

RAIZ = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Caso:
    """Geometría e incidencias de un par de ciclos."""

    nombre: str
    lado: int = 30
    instante: float = 0.2
    xy: tuple[int, int] = (0, 0)
    giro: int = 0
    acercamiento: int = 0
    oclusion: bool = False
    gemelos: bool = False


CASOS = (
    Caso("nominal"),
    Caso("pequeno_temprano", 27, 0.2, (8, -4), 8, 6),
    Caso("grande_temprano", 33, 0.2, (-8, 4), -8, 6),
    Caso("pequeno_tardio", 27, 0.4, (-14, -4), -12, 8),
    Caso("grande_tardio", 33, 0.4, (14, 4), 12, 8),
    Caso("oclusion_distintos", oclusion=True),
    Caso("oclusion_gemelos", oclusion=True, gemelos=True),
)


def _ejecutar(demo: Demo, pieza: str, caso: Caso, robusto: bool) -> dict:
    seleccion = demo.seleccionar(*PUNTOS[pieza], gemelos=caso.gemelos)
    if seleccion.objetivo_evaluacion != pieza:
        raise RuntimeError(f"El clic del protocolo no seleccionó {pieza} en {caso.nombre}.")
    otra = next(nombre for nombre in PIEZAS if nombre != pieza)
    signo = np.sign(demo.celda.datos.body(pieza).xpos[1] - demo.celda.datos.body(otra).xpos[1])
    demo.celda.desplazar_pieza(otra, 0, signo * caso.acercamiento)
    iniciales = {nombre: demo.celda.datos.body(nombre).xpos.copy() for nombre in PIEZAS}
    control: dict = {}
    eventos: list[dict] = []

    def mover() -> None:
        if caso.giro:
            demo.celda.desplazar_pieza(pieza, *caso.xy, giro_deg=caso.giro)

    muestras = list(
        demo.movimiento(
            seleccion,
            control,
            corregir=True,
            robusto=robusto,
            momento=caso.instante,
            ocluir_revision=caso.oclusion,
            intervencion=mover,
            eventos=eventos,
        )
    )
    agarre = next((i for i, muestra in enumerate(muestras) if muestra.fase == "Agarre"), None)
    error = None
    if agarre is not None:
        verdad = np.asarray(muestras[agarre - 1].posiciones[pieza][:2]) * 1000
        error = round(float(np.linalg.norm(control["xy_mando_mm"] - verdad)), 3)

    return {
        "robot": demo.celda.robot.nombre,
        "pieza": pieza,
        "caso": caso.nombre,
        "modo": "robusto" if robusto else "revision_unica",
        "lado_mm": caso.lado,
        "perturbacion_s": caso.instante if caso.giro else None,
        "dx_mm": caso.xy[0],
        "dy_mm": caso.xy[1],
        "giro_deg": caso.giro,
        "acercamiento_mm": caso.acercamiento,
        "ocluida": caso.oclusion,
        "centro_preagarre_error_mm": error,
        "fase_agarre": agarre is not None,
        "agarre_vecina": any(otra in muestra.contacto_doble for muestra in muestras),
        "revisiones_s": " ".join(f"{e['t_sim_s']:.2f}" for e in eventos if e["evento"] == "revision"),
        "recuperacion": control.get("recuperacion"),
        "revision": control.get("revision"),
        "ultima_revision_ms": round(control.get("revision_ms", 0), 2),
        "duracion_sim_s": round(muestras[-1].tiempo, 3),
        "fase_final": muestras[-1].fase,
        "motivo": control.get("motivo"),
    } | puntuar_ciclo(pieza, iniciales, muestras)


def comparar(salida: Path, dispositivo: str) -> None:
    """Escribe los intentos pareados y el entorno que los produjo."""
    from .seleccion_sam2 import SeleccionSam2

    seguidor = SeleccionSam2(dispositivo)
    filas = []
    for (robot, modelo), lado in product(MODELOS.items(), sorted({caso.lado for caso in CASOS})):
        demo = Demo(RAIZ / modelo, dispositivo, robot, lado_mm=lado, seguidor=seguidor)
        try:
            casos = (caso for caso in CASOS if caso.lado == lado)
            filas.extend(
                _ejecutar(demo, pieza, caso, robusto) for caso, pieza, robusto in product(casos, PIEZAS, (False, True))
            )
        finally:
            demo.celda.cerrar()
        print(f"{robot}, {lado} mm: {len(filas)} intentos acumulados", flush=True)
    salida.parent.mkdir(parents=True, exist_ok=True)
    _csv(salida, filas)
    salida.with_suffix(".entorno.txt").write_text(
        f"Python {platform.python_version()}\nMuJoCo {mj.__version__}\nOpenCV {cv2.__version__}\n"
        f"SAM 2.1 Hiera Tiny ({dispositivo})\nMUJOCO_GL={os.getenv('MUJOCO_GL', 'predeterminado')}\n",
        encoding="utf-8",
    )


def main() -> None:
    """Ejecuta el protocolo reservado completo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    parser.add_argument("--dispositivo", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    comparar(args.salida, args.dispositivo)


if __name__ == "__main__":
    main()
