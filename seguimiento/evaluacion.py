"""Evalúa varios seguidores sobre las mismas secuencias y resume los resultados."""

import math
import platform
import time
from collections.abc import Callable, Iterable, Sequence

import cv2
import mujoco
import numpy as np

from . import __version__, escena, metricas
from .guion import CONDICIONES, REFERENCIA
from .seguidores import crear

# Métricas que se promedian entre secuencias.
RESUMIDAS = (
    "iou_visible",
    "iou_con_ausencias",
    "tasa_perdida",
    "falsa_presencia",
    "recuperacion",
    "fotogramas_hasta_recuperar",
    "distancia_contorno_px",
)
# Criterios del protocolo.
CONDICIONES_RECUPERACION = ("salida", "oculto")  # H2
CAIDA_MINIMA = 0.05  # H3, en IoU con ausencias
TAMANO = ("pequeno", "movimiento")  # análisis secundario del contorno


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

    series = {nombre: {"iou": [], "prediccion": [], "ms": [], "contorno": []} for nombre in nombres}
    verdad: list[int] = []
    for fotograma in iterador:
        verdad.append(int(fotograma.mascara.sum()))
        for nombre, seguidor in seguidores.items():
            inicio = time.perf_counter()
            mascara = seguidor.actualizar(fotograma.imagen)
            series[nombre]["ms"].append(1000 * (time.perf_counter() - inicio))
            series[nombre]["iou"].append(metricas.iou(mascara, fotograma.mascara))
            series[nombre]["prediccion"].append(int(mascara.sum()))
            series[nombre]["contorno"].append(metricas.distancia_contorno(mascara, fotograma.mascara))
    if not verdad:
        raise ValueError("La secuencia necesita al menos dos fotogramas")

    salida = {}
    for nombre, serie in series.items():
        resumen = metricas.resumir(serie["iou"], verdad, serie["prediccion"], **umbrales, distancias=serie["contorno"])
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


def _mcnemar(solo_a: int, solo_b: int) -> float:
    """Valor p exacto y bilateral de McNemar a partir de las parejas discordantes."""
    total = solo_a + solo_b
    if total == 0:
        return 1.0
    cola = sum(math.comb(total, k) for k in range(min(solo_a, solo_b) + 1)) / 2**total
    return min(1.0, 2 * cola)


def _recuperaciones(tabla: dict, condicion: str, otros: Sequence[str], estudiado: str) -> dict:
    """Secuencias con todas las ausencias recuperadas, pareadas con cada referencia."""
    semillas = [s for c, s in tabla if c == condicion and tabla[c, s][estudiado]["recuperacion"] is not None]
    exito = {n: [tabla[condicion, s][n]["recuperacion"] == 1 for s in semillas] for n in (estudiado, *otros)}
    frente = {}
    for nombre in otros:
        parejas = list(zip(exito[estudiado], exito[nombre], strict=True))
        solo_estudiado = sum(a and not b for a, b in parejas)
        solo_otro = sum(b and not a for a, b in parejas)
        frente[nombre] = {
            "solo_estudiado": solo_estudiado,
            "solo_referencia": solo_otro,
            "p_mcnemar": _mcnemar(solo_estudiado, solo_otro),
        }
    return {"n": len(semillas), "recuperadas": {n: sum(v) for n, v in exito.items()}, "frente": frente}


def comparar(secuencias: Sequence[dict], nombres: Sequence[str], estadistica: dict, estudiado: str = "sam2") -> dict:
    """Comparaciones pareadas por semilla definidas en el protocolo.

    Args:
        secuencias: registros con ``condicion``, ``semilla`` y ``seguidores``.
        nombres: seguidores evaluados.
        estadistica: sección ``estadistica`` de la configuración.
        estudiado: seguidor sobre el que se formulan las hipótesis.

    Returns:
        ``frente_al_mejor`` (estudiado menos el mejor de los demás en cada condición, en
        IoU con ausencias), ``caida`` (referencia menos condición difícil), ``recuperacion``
        y ``contorno_tamano`` (distancia de contorno de ``pequeno`` menos la de
        ``movimiento``). Vacío si el seguidor estudiado no se evaluó.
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
        # El mejor se elige con los mismos datos, lo que favorece a las referencias.
        mejor = max(otros, key=lambda n: sum(tabla[condicion, s][n][clave] for s in semillas))
        parejas = [(tabla[condicion, s][estudiado][clave], tabla[condicion, s][mejor][clave]) for s in semillas]
        frente[condicion] = {"mejor": mejor, **_diferencia(parejas, estadistica)}
    caida = {}
    for dificil, referencia in REFERENCIA.items():
        comunes = [s for c, s in tabla if c == dificil and (referencia, s) in tabla]
        if comunes:
            parejas = [(tabla[referencia, s][estudiado][clave], tabla[dificil, s][estudiado][clave]) for s in comunes]
            caida[dificil] = {"referencia": referencia, **_diferencia(parejas, estadistica)}
    recuperacion = {
        c: _recuperaciones(tabla, c, otros, estudiado) for c in CONDICIONES_RECUPERACION if c in condiciones
    }
    pequeno, referencia = TAMANO
    medida = "distancia_contorno_px"
    parejas = [
        (tabla[pequeno, s][estudiado].get(medida), tabla[referencia, s][estudiado].get(medida))
        for c, s in tabla
        if c == pequeno and (referencia, s) in tabla
    ]
    parejas = [(a, b) for a, b in parejas if a is not None and b is not None]
    return {
        "frente_al_mejor": frente,
        "caida": caida,
        "recuperacion": recuperacion,
        "contorno_tamano": _diferencia(parejas, estadistica) if parejas else None,
    }


def veredictos(comparaciones: dict) -> dict:
    """Aplica los criterios del protocolo. ``None`` significa que faltan datos para decidir.

    H1: la ventaja sobre el mejor tiene el intervalo por encima de cero en todas las
    condiciones. H2: en cada condición de recuperación, más secuencias recuperadas que
    cada referencia. H3: alguna condición difícil cae al menos :data:`CAIDA_MINIMA` con
    el intervalo por encima de cero.
    """
    frente = comparaciones.get("frente_al_mejor", {})
    h1 = None
    if set(frente) == set(CONDICIONES) and all(v["ic"] for v in frente.values()):
        h1 = all(v["ic"][0] > 0 for v in frente.values())
    recuperacion = comparaciones.get("recuperacion", {})
    h2 = None
    if set(recuperacion) == set(CONDICIONES_RECUPERACION) and all(
        v["n"] and v["frente"] for v in recuperacion.values()
    ):
        h2 = all(
            d["solo_estudiado"] > d["solo_referencia"] for v in recuperacion.values() for d in v["frente"].values()
        )
    caida = comparaciones.get("caida", {})
    h3 = None
    if set(caida) == set(REFERENCIA) and all(v["ic"] for v in caida.values()):
        h3 = any(v["media"] >= CAIDA_MINIMA and v["ic"][0] > 0 for v in caida.values())
    return {"H1": h1, "H2": h2, "H3": h3}


def equipo() -> dict:
    """Sistema y versiones de las bibliotecas que producen las cifras."""
    return {
        "sistema": platform.platform(),
        "procesador": platform.processor(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "opencv": cv2.__version__,
        "mujoco": mujoco.__version__,
    }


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
        "equipo": equipo(),
        "config": config,
        "modelos": modelos,
        "fotogramas_por_secuencia": fotogramas or config["secuencia"]["fotogramas"],
        "secuencias": secuencias,
        "resumen": agregar(secuencias, nombres, config["estadistica"]),
        "comparaciones": comparar(secuencias, nombres, config["estadistica"]),
    }
