"""Controles negativos y casos adversos de la célula de manipulación."""

import argparse
from pathlib import Path

from .ensayo_celda import Pose, _ciclo, _csv, _preparar
from .manipulacion import MODELOS, PIEZAS, Celda

PRUEBAS = (
    ("pinza_abierta", 0, 1.30, 0),
    ("friccion_minima", 0, 0.06, 0),
    ("giro_amplio", 35, 1.30, 0),
    ("giro_y_friccion", 25, 0.18, 0),
    ("sesgo_xy", 0, 1.30, 12),
    ("fuera_alcance", 0, 1.30, 400),
)


def main() -> None:
    """Ejecuta los seis tratamientos para las cuatro combinaciones brazo y pieza."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    ruta = parser.parse_args().salida
    ruta.mkdir(parents=True, exist_ok=True)
    filas = []
    for robot, modelo in MODELOS.items():
        celda = Celda(modelo, robot)
        try:
            rango = celda.modelo.actuator_ctrlrange[-1].copy()
            limitado = celda.modelo.actuator_ctrllimited[-1]
            for pieza in PIEZAS:
                for ensayo, giro, friccion, sesgo in PRUEBAS:
                    xy = _preparar(celda, pieza, Pose(0, 0, giro, friccion))
                    if ensayo == "pinza_abierta":
                        celda.modelo.actuator_ctrlrange[-1] = celda.robot.abierto
                        celda.modelo.actuator_ctrllimited[-1] = True
                    try:
                        datos = _ciclo(celda, pieza, xy + [sesgo / 1000, 0])
                    finally:
                        celda.modelo.actuator_ctrlrange[-1] = rango
                        celda.modelo.actuator_ctrllimited[-1] = limitado
                    filas.append(
                        {
                            "robot": robot,
                            "pieza": pieza,
                            "ensayo": ensayo,
                            "giro_deg": giro,
                            "friccion": friccion,
                            "sesgo_x_mm": sesgo,
                        }
                        | datos
                    )
        finally:
            celda.cerrar()
    _csv(ruta / "limites.csv", filas)


if __name__ == "__main__":
    main()
