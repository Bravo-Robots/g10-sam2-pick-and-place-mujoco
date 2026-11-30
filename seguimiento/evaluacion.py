"""Evalúa varios seguidores sobre las mismas secuencias y resume los resultados."""

import platform
import time
from collections.abc import Callable, Iterable, Sequence

import cv2
import mujoco
import numpy as np

from . import __version__, escena, metricas
from .guion import REFERENCIA
from .seguidores import crear

# Métricas que se promedian entre secuencias.
RESUMIDAS = (
    "iou_visible",
    "iou_con_ausencias",
    "tasa_perdida",
    "falsa_presencia",
    "recuperacion",
    "fotogramas_hasta_recuperar",
)


def evaluar_secuencia(fotogramas: Iterable[escena.Fotograma], nombres: Sequence[str], umbrales: dict) -> dict:
    """Pasa una secuencia por todos los seguidores a la vez.

    Args:
        fotogramas: secuencia ordenada; el primero inicia los seguidores.
        nombres: seguidores a comparar.
        umbrales: sección ``metricas`` de la configuración.

    Returns:
        Por seguidor, las métricas de :func:`seguimiento.metricas.resumir` y la latencia.

    Raises:
        ValueError: si hay menos de dos fotogramas o el objetivo no se ve en el primero.
    """
    iterador = iter(fotogramas)
    primero = next(iterador, None)
    if primero is None or primero.mascara.sum() < umbrales["area_minima"]:
        raise ValueError("El objetivo debe verse en el primer fotograma")
    seguidores = {nombre: crear(nombre) for nombre in nombres}
    for seguidor in seguidores.values():
        seguidor.iniciar(primero.imagen, primero.mascara)

    series = {nombre: {"iou": [], "prediccion": [], "ms": []} for nombre in nombres}
    verdad: list[int] = []
    for fotograma in iterador:
        verdad.append(int(fotograma.mascara.sum()))
        for nombre, seguidor in seguidores.items():
            inicio = time.perf_counter()
            mascara = seguidor.actualizar(fotograma.imagen)
            series[nombre]["ms"].append(1000 * (time.perf_counter() - inicio))
            series[nombre]["iou"].append(metricas.iou(mascara, fotograma.mascara))
            series[nombre]["prediccion"].append(int(mascara.sum()))
    if not verdad:
        raise ValueError("La secuencia necesita al menos dos fotogramas")

    salida = {}
    for nombre, serie in series.items():
        resumen = metricas.resumir(serie["iou"], verdad, serie["prediccion"], **umbrales)
        resumen["latencia_ms_mediana"] = float(np.median(serie["ms"]))
        resumen["latencia_ms_p95"] = float(np.percentile(serie["ms"], 95))
        salida[nombre] = resumen
    return salida


def agregar(secuencias: Sequence[dict], nombres: Sequence[str], estadistica: dict) -> dict:
    """Media e intervalo por condición y seguidor.

    Args:
        secuencias: registros con ``condicion`` y ``seguidores``.
        nombres: seguidores incluidos.
        estadistica: sección ``estadistica`` de la configuración.
    """
    tabla: dict = {}
    for condicion in dict.fromkeys(s["condicion"] for s in secuencias):
        propias = [s for s in secuencias if s["condicion"] == condicion]
        tabla[condicion] = {}
        for nombre in nombres:
            resumen = {}
            for metrica in (*RESUMIDAS, "latencia_ms_mediana"):
                valores = [s["seguidores"][nombre][metrica] for s in propias]
                resumen[metrica] = metricas.bootstrap([v for v in valores if v is not None], **estadistica)
            tabla[condicion][nombre] = resumen
    return tabla


def _diferencia(parejas: Sequence[tuple[float, float]], estadistica: dict) -> dict:
    """Media e intervalo de ``a - b`` sobre parejas de la misma semilla."""
    return metricas.bootstrap([a - b for a, b in parejas], **estadistica)


def comparar(secuencias: Sequence[dict], nombres: Sequence[str], estadistica: dict, estudiado: str = "sam2") -> dict:
    """Comparaciones pareadas por semilla del protocolo, en IoU con ausencias.

    Args:
        secuencias: registros con ``condicion``, ``semilla`` y ``seguidores``.
        nombres: seguidores evaluados.
        estadistica: sección ``estadistica`` de la configuración.
        estudiado: seguidor sobre el que se formulan las hipótesis.

    Returns:
        ``frente_al_mejor`` (estudiado menos el mejor de los demás en cada condición) y
        ``caida`` (referencia menos condición difícil, para el estudiado). Vacío si el
        seguidor estudiado no se evaluó.
    """
    if estudiado not in nombres:
        return {}
    clave = "iou_con_ausencias"
    tabla = {(s["condicion"], s["semilla"]): s["seguidores"] for s in secuencias}
    condiciones = dict.fromkeys(s["condicion"] for s in secuencias)
    otros = [n for n in nombres if n != estudiado]
    frente = {}
    for condicion in condiciones:
        semillas = [semilla for c, semilla in tabla if c == condicion]
        if not otros:
            break
        mejor = max(otros, key=lambda n: sum(tabla[condicion, s][n][clave] for s in semillas))
        parejas = [(tabla[condicion, s][estudiado][clave], tabla[condicion, s][mejor][clave]) for s in semillas]
        frente[condicion] = {"mejor": mejor, **_diferencia(parejas, estadistica)}
    caida = {}
    for dificil, referencia in REFERENCIA.items():
        comunes = [s for c, s in tabla if c == dificil and (referencia, s) in tabla]
        if comunes:
            parejas = [(tabla[referencia, s][estudiado][clave], tabla[dificil, s][estudiado][clave]) for s in comunes]
            caida[dificil] = {"referencia": referencia, **_diferencia(parejas, estadistica)}
    return {"frente_al_mejor": frente, "caida": caida}


def ejecutar(
    config: dict,
    semillas: Sequence[int],
    condiciones: Sequence[str],
    nombres: Sequence[str],
    progreso: Callable[[str], None] = lambda _: None,
    fotogramas: int | None = None,
) -> dict:
    """Evalúa todas las combinaciones y devuelve un informe serializable en JSON."""
    secuencias = []
    modelos: dict = {}
    for condicion in condiciones:
        for semilla in semillas:
            resultado = evaluar_secuencia(
                escena.secuencia(semilla, condicion, config, fotogramas), nombres, config["metricas"]
            )
            secuencias.append({"semilla": semilla, "condicion": condicion, "seguidores": resultado})
            progreso(f"{condicion} · semilla {semilla}")
    for nombre in nombres:
        datos = crear(nombre).informe()
        if datos:
            modelos[nombre] = datos
    return {
        "version": __version__,
        "equipo": {
            "sistema": platform.platform(),
            "procesador": platform.processor(),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "opencv": cv2.__version__,
            "mujoco": mujoco.__version__,
        },
        "config": config,
        "modelos": modelos,
        "fotogramas_por_secuencia": fotogramas or config["secuencia"]["fotogramas"],
        "secuencias": secuencias,
        "resumen": agregar(secuencias, nombres, config["estadistica"]),
        "comparaciones": comparar(secuencias, nombres, config["estadistica"]),
    }
