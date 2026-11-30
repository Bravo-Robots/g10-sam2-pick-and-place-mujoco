"""Figura de resultados a partir de los datos guardados: ``python -m seguimiento.figuras``.

Necesita Matplotlib (``requirements-figuras.txt``). No recalcula nada: dibuja las medias
e intervalos que contiene el informe del estudio.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from .estudio import RESULTADOS  # noqa: E402
from .guion import BASICAS, REFERENCIA  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "evidencia" / "confirmatorio" / "iou.png"
METRICA = "iou_con_ausencias"

# Paleta validada para daltonismo; el suelo va en gris por ser una referencia de contexto.
SERIES = (
    ("sam2", "SAM 2.1 tiny", "#2a78d6", "o"),
    ("flujo", "Flujo óptico", "#eb6834", "s"),
    ("color", "Color (CamShift)", "#1baf7a", "D"),
    ("estatico", "Máscara fija", "#8a8984", "v"),
)
SUPERFICIE, TINTA, TINTA_SUAVE, REJILLA = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3de"
SEPARACION = 0.19  # distancia vertical entre series de una misma condición
HUECO_GRUPOS = 0.8  # filas vacías entre condiciones básicas y difíciles


def dibujar(informe: dict, destino: Path) -> Path:
    """Gráfica de puntos con intervalo, una fila por condición.

    Args:
        informe: contenido del JSON del estudio.
        destino: fichero PNG.

    Returns:
        La ruta escrita.
    """
    condiciones = [*BASICAS, *REFERENCIA]
    filas = {c: i + (HUECO_GRUPOS if c in REFERENCIA else 0) for i, c in enumerate(condiciones)}
    figura, eje = plt.subplots(figsize=(9, 7.4), dpi=160)
    figura.patch.set_facecolor(SUPERFICIE)
    eje.set_facecolor(SUPERFICIE)
    for orden, (nombre, etiqueta, tono, marca) in enumerate(SERIES):
        desvio = (orden - (len(SERIES) - 1) / 2) * SEPARACION
        medidas = [informe["resumen"][c][nombre][METRICA] for c in condiciones]
        x = [m["media"] for m in medidas]
        y = [filas[c] + desvio for c in condiciones]
        errores = [
            [m["media"] - m["ic"][0] for m in medidas],
            [m["ic"][1] - m["media"] for m in medidas],
        ]
        eje.errorbar(
            x,
            y,
            xerr=errores,
            fmt=marca,
            color=tono,
            label=etiqueta,
            markersize=5.5,
            markeredgecolor=SUPERFICIE,
            markeredgewidth=0.8,
            elinewidth=1.6,
            capsize=0,
        )
    eje.set_yticks([filas[c] for c in condiciones], condiciones)
    eje.invert_yaxis()
    eje.set_xlim(0, 1.02)
    eje.set_xlabel("IoU medio con ausencias (1 = perfecto)", color=TINTA_SUAVE)
    eje.tick_params(colors=TINTA, length=0)
    eje.grid(axis="x", color=REJILLA, linewidth=0.8)
    eje.set_axisbelow(True)
    for borde in eje.spines.values():
        borde.set_visible(False)
    limite = filas[BASICAS[-1]] + (filas[next(iter(REFERENCIA))] - filas[BASICAS[-1]]) / 2
    eje.axhline(limite, color=TINTA_SUAVE, linewidth=0.8)
    eje.text(0.0, limite + 0.02, "difíciles", color=TINTA_SUAVE, fontsize=8, va="top")
    secuencias = informe["resumen"]["estable"]["sam2"][METRICA]["n"]
    eje.set_title(
        f"Seguimiento por condición · simulación, {secuencias} secuencias por fila · intervalo 95 %",
        color=TINTA,
        fontsize=11,
        loc="left",
        pad=30,
    )
    eje.legend(
        loc="lower left",
        bbox_to_anchor=(0, 1.0),
        ncol=len(SERIES),
        frameon=False,
        fontsize=8.5,
        labelcolor=TINTA,
        handletextpad=0.3,
        columnspacing=1.4,
    )
    figura.tight_layout()
    destino.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(destino, facecolor=SUPERFICIE)
    plt.close(figura)
    return destino


if __name__ == "__main__":
    print(dibujar(json.loads((RAIZ / RESULTADOS).read_text(encoding="utf-8")), SALIDA))
