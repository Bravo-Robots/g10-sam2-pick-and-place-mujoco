"""Ajusta y comprueba la proyección de una cámara al plano de recogida."""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

COLUMNAS = ("u_px", "v_px", "x_mm", "y_mm")


def _leer(ruta: Path, minimo: int) -> np.ndarray:
    with ruta.open(newline="", encoding="utf-8-sig") as archivo:
        lector = csv.DictReader(archivo)
        if not set(COLUMNAS).issubset(lector.fieldnames or ()):
            raise ValueError(f"{ruta}: se requieren las columnas {', '.join(COLUMNAS)}.")
        try:
            puntos = np.array([[float(fila[c]) for c in COLUMNAS] for fila in lector], dtype=np.float64)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{ruta}: todas las coordenadas deben ser números.") from error
    if len(puntos) < minimo or not np.isfinite(puntos).all():
        raise ValueError(f"{ruta}: faltan puntos o hay valores no finitos. Mínimo: {minimo}.")
    for pares in (puntos[:, :2], puntos[:, 2:]):
        if len(np.unique(pares, axis=0)) != len(pares):
            raise ValueError(f"{ruta}: hay puntos duplicados.")
        if np.linalg.matrix_rank(pares - pares.mean(axis=0)) < 2:
            raise ValueError(f"{ruta}: los puntos deben cubrir una superficie.")
    return puntos


def calibrar(ajuste: Path, comprobacion: Path, max_error_mm: float = 3.0) -> dict:
    """Ajusta con un CSV y evalúa el error milimétrico con otro independiente."""
    if not np.isfinite(max_error_mm) or max_error_mm <= 0:
        raise ValueError("El límite de error debe ser positivo y finito.")
    patron = _leer(ajuste, 4)
    prueba = _leer(comprobacion, 4)
    if set(map(tuple, patron[:, 2:])) & set(map(tuple, prueba[:, 2:])):
        raise ValueError("Usa puntos físicos diferentes para el ajuste y la comprobación.")
    homografia, _ = cv2.findHomography(patron[:, :2], patron[:, 2:], method=0)
    if homografia is None or np.linalg.matrix_rank(homografia) < 3:
        raise ValueError("No se pudo ajustar una homografía invertible.")
    pixeles = np.column_stack((prueba[:, :2], np.ones(len(prueba))))
    proyectados = pixeles @ homografia.T
    if np.any(np.isclose(proyectados[:, 2], 0)):
        raise ValueError("Algún punto de comprobación no se proyecta en el plano.")
    errores = np.linalg.norm(proyectados[:, :2] / proyectados[:, 2:] - prueba[:, 2:], axis=1)
    return {
        "homografia_px_a_mm": homografia.tolist(),
        "n_ajuste": len(patron),
        "n_comprobacion": len(prueba),
        "rmse_mm": float(np.sqrt(np.mean(errores**2))),
        "max_mm": float(errores.max()),
        "errores_mm": errores.tolist(),
        "limite_max_mm": max_error_mm,
        "apta": bool(errores.max() <= max_error_mm),
    }


def main() -> None:
    """Escribe el informe JSON y devuelve un código de error si no supera el límite."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ajuste", type=Path)
    parser.add_argument("comprobacion", type=Path)
    parser.add_argument("salida", type=Path)
    parser.add_argument("--max-error-mm", type=float, default=3.0)
    args = parser.parse_args()
    try:
        resultado = calibrar(args.ajuste, args.comprobacion, args.max_error_mm)
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(resultado, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(f"RMSE: {resultado['rmse_mm']:.2f} mm, máximo: {resultado['max_mm']:.2f} mm. {args.salida}")
    if not resultado["apta"]:
        parser.exit(1, "La calibración supera el límite de error.\n")


if __name__ == "__main__":
    main()
