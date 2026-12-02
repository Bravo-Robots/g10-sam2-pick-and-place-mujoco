"""Compara el ciclo de un clic con la corrección XY en ensayos pareados de MuJoCo."""

import argparse
from itertools import product
from pathlib import Path

import numpy as np

from .demo import Demo
from .ensayo_celda import _csv
from .manipulacion import MODELOS, PIEZAS, TIEMPO_REVISION, puntuar_ciclo

PUNTOS = {"azul": (335, 231), "naranja": (360, 122)}
AMPLITUDES = (6, 12, 18)
DESPLAZAMIENTOS = [(0, 0)] + [
    (signo * mm, 0) if eje == "x" else (0, signo * mm) for mm, eje, signo in product(AMPLITUDES, ("x", "y"), (-1, 1))
]


DIAGONALES = [
    (signo_x * dx, signo_y * dy) for (dx, dy), signo_x, signo_y in product(((5, 15), (9, 11)), (-1, 1), (-1, 1))
]
MODOS = ("actual", "corregido_xy", "corregido")


def comparar(ruta: Path, dispositivo: str, *, incluir_diagonales: bool = False) -> None:
    """Compara la consigna inicial, la corrección XY y la apertura reducida."""
    casos = [("axial", xy) for xy in DESPLAZAMIENTOS]
    if incluir_diagonales:
        casos.extend(("diagonal", xy) for xy in DIAGONALES)
    filas = []
    for robot, modelo in MODELOS.items():
        demo = Demo(modelo, dispositivo, robot)
        try:
            for pieza, (serie, (dx, dy)) in product(PUNTOS, casos):
                for modo in MODOS:
                    seleccion = demo.seleccionar(*PUNTOS[pieza])
                    assert seleccion.objetivo_evaluacion == pieza
                    iniciales = {nombre: demo.celda.datos.body(nombre).xpos.copy() for nombre in PIEZAS}
                    control: dict = {}
                    muestras = list(
                        demo.movimiento(
                            seleccion,
                            control,
                            corregir=modo != "actual",
                            desplazamiento_mm=(dx, dy),
                            reducir_apertura=modo == "corregido",
                        )
                    )
                    assert not (dx or dy) or control.get("t_desplazamiento_s") == 0.2
                    verdad = next(m.posiciones[pieza][:2] for m in muestras if round(m.tiempo, 3) == TIEMPO_REVISION)
                    error = np.linalg.norm(np.asarray(control["xy_mando_mm"]) - np.asarray(verdad) * 1000)
                    fallo = control.get("revision") == "rechazada"
                    filas.append(
                        {
                            "robot": robot,
                            "pieza": pieza,
                            "serie": serie,
                            "dx_mm": dx,
                            "dy_mm": dy,
                            "modo": modo,
                            "apertura_recogida_rad": control.get("apertura_recogida_rad", demo.celda.robot.abierto),
                            "revision": control.get("revision", "omitida"),
                            "motivo": control.get("motivo"),
                            "error_consigna_xy_mm": round(float(error), 3),
                            "xy_real_x_mm": round(verdad[0] * 1000, 3),
                            "xy_real_y_mm": round(verdad[1] * 1000, 3),
                            "mando_x_mm": round(control["xy_mando_mm"][0], 3),
                            "mando_y_mm": round(control["xy_mando_mm"][1], 3),
                            "t_revision_s": control.get("t_revision_s"),
                            "revision_ms": control.get("revision_ms"),
                            "duracion_sim_s": round(muestras[-1].tiempo, 3),
                        }
                        | (
                            {"exito": False, "contacto_ambos_dedos": False}
                            if fallo
                            else puntuar_ciclo(pieza, iniciales, muestras)
                        )
                    )
        finally:
            demo.celda.cerrar()
        print(f"{robot}: {len(filas)} ciclos acumulados", flush=True)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    _csv(ruta, filas)


def main() -> None:
    """Escribe la tabla completa de resultados."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    parser.add_argument("--dispositivo", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--diagonales", action="store_true", help="Añade 32 condiciones diagonales reservadas")
    args = parser.parse_args()
    comparar(args.salida, args.dispositivo, incluir_diagonales=args.diagonales)


if __name__ == "__main__":
    main()
