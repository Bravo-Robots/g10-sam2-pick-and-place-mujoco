"""Guion de cada secuencia: dónde están cámara, objetos, barra y luz en cada fotograma.

No usa MuJoCo: produce números que :mod:`seguimiento.escena` convierte en imágenes. Así
se puede comprobar la trayectoria sin tarjeta gráfica.

Convenio: metros, eje Z hacia arriba, mesa en z = 0 y objetivo cerca del origen.

Cada condición difícil cambia un solo factor respecto de su condición de referencia
(:data:`REFERENCIA`) y usa, con la misma semilla, el mismo movimiento de cámara.
"""

from dataclasses import dataclass

import numpy as np

BASICAS = ("estable", "movimiento", "oclusion", "salida", "distractores", "luz")
# Condición difícil -> condición básica con la que se compara por parejas.
REFERENCIA = {
    "degradada": "movimiento",
    "pequeno": "movimiento",
    "camuflaje": "movimiento",
    "cruce": "estable",
    "oculto": "oclusion",
}
CONDICIONES = (*BASICAS, *REFERENCIA)
CON_MOVIMIENTO_RAPIDO = ("movimiento", "degradada", "pequeno", "camuflaje")

DISTANCIA = 0.75  # m, de la cámara al punto que mira
ELEVACION = 48.0  # grados sobre la mesa
AZIMUT = 90.0  # grados; la cámara parte mirando hacia +Y
ALTURA_MIRA = 0.03  # m, altura del punto mirado

LATERAL_FUERA = 0.85  # m que se aparta la mira para sacar el objetivo del encuadre
FRACCION_CAMARA_BARRA = 0.35  # posición de la barra entre el objetivo (0) y la cámara (1)
RECORRIDO_BARRA = 0.30  # m a cada lado del eje de visión
CAIDA_LUZ = 0.75  # fracción de intensidad que se pierde en el punto más oscuro
# Desplazamiento acumulado de la mira cuando el objetivo desaparece. Sin él, la cámara volvería
# al punto de partida y repetir la máscara inicial bastaría para «recuperar» el objetivo.
DERIVA_MIRA = 0.10  # m
# Tramos, en avance de 0 a 1, de la pantalla de la condición ``oculto``: entra, tapa y sale.
PANTALLA_ENTRA = (0.18, 0.28)
PANTALLA_SALE = (0.72, 0.82)
MOVIMIENTO_OCULTO = (0.40, 0.60)  # el objetivo se desplaza mientras está tapado
RECORRIDO_PANTALLA = 0.75  # m desde fuera del encuadre hasta su sitio
TRAMO_CRUCE = (0.2, 0.8)


@dataclass(frozen=True)
class Instante:
    """Estado de la escena en un fotograma."""

    camara: np.ndarray  # posición de la cámara (3,)
    mira: np.ndarray  # punto al que apunta (3,)
    objetivo: np.ndarray  # posición horizontal del objetivo (2,)
    distractores: np.ndarray | None  # posiciones horizontales (n, 2), n <= 2, de los objetos iguales
    barra: np.ndarray | None  # centro de la barra oclusora (3,), o None si está retirada
    luz: float  # factor sobre la intensidad de las luces
    pantalla: np.ndarray | None = None  # centro de la pantalla opaca (3,), o None


def _pulso(t: float, inicio: float, fin: float) -> float:
    """Subida y bajada suaves: 0 fuera de [inicio, fin] y 1 en el centro."""
    if not inicio < t < fin:
        return 0.0
    return float(np.sin(np.pi * (t - inicio) / (fin - inicio)) ** 2)


def _posicion_camara(mira: np.ndarray, azimut: float, elevacion: float, distancia: float) -> np.ndarray:
    """Posición de una cámara orbital que apunta a ``mira``."""
    az, el = np.radians(azimut), np.radians(elevacion)
    direccion = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), -np.sin(el)])
    return mira - distancia * direccion


def _rampa(valor: float, inicio: float, fin: float) -> float:
    """Transición suave de 0 (antes de ``inicio``) a 1 (después de ``fin``)."""
    u = float(np.clip((valor - inicio) / (fin - inicio), 0.0, 1.0))
    return u * u * (3 - 2 * u)


def generar(
    semilla: int, condicion: str, fotogramas: int, fps: int, dificultad: dict, desfase: float = 0.0
) -> list[Instante]:
    """Crea el guion completo de una secuencia.

    El primer instante siempre deja el objetivo visible y sin barra, porque en él se
    señala el objeto.

    Args:
        semilla: determina fases y sentidos del movimiento.
        condicion: una de :data:`CONDICIONES`.
        fotogramas: longitud de la secuencia; al menos 2.
        fps: fotogramas por segundo del guion.
        dificultad: sección ``dificultad`` de la configuración.
        desfase: fracción de fotograma que se suma al tiempo, para muestrear la exposición.

    Raises:
        ValueError: si la condición no existe o los tamaños no son válidos.
    """
    if condicion not in CONDICIONES:
        raise ValueError(f"Condición desconocida: {condicion}")
    if fotogramas < 2 or fps <= 0:
        raise ValueError("Se necesitan al menos 2 fotogramas y fps positivos")
    # El segundo número separa este generador del que usa la escena para el aspecto.
    rng = np.random.default_rng([semilla, 2])
    fase = rng.uniform(0, 2 * np.pi, size=3)
    sentido = float(rng.choice((-1.0, 1.0)))
    base = rng.uniform(-0.02, 0.02, size=2)

    rapida = condicion in CON_MOVIMIENTO_RAPIDO
    amplitud_azimut = 38.0 if rapida else 9.0  # grados
    frecuencia = 0.55 if rapida else 0.18  # Hz
    amplitud_distancia = 0.16 if rapida else 0.03  # m
    amplitud_mira = 0.09 if rapida else 0.02  # m

    guion: list[Instante] = []
    for i in range(fotogramas):
        t = (i + desfase) / fps
        avance = (i + desfase) / (fotogramas - 1)  # 0 al principio, 1 al final
        onda = np.sin(2 * np.pi * frecuencia * t + fase) - np.sin(fase)  # cero en t = 0

        objetivo = base + 0.015 * onda[:2]
        mira = np.array([amplitud_mira * onda[0], amplitud_mira * onda[1] * 0.6, ALTURA_MIRA])
        if condicion in ("oclusion", "salida", "oculto"):
            mira[0] += sentido * DERIVA_MIRA * avance * avance * (3 - 2 * avance)  # rampa suave de 0 a 1
        if condicion == "salida":
            mira[0] += sentido * LATERAL_FUERA * _pulso(avance, 0.25, 0.75)
        camara = _posicion_camara(
            mira,
            AZIMUT + amplitud_azimut * onda[2] / 2,
            ELEVACION,
            DISTANCIA + amplitud_distancia * onda[1] / 2,
        )

        # Solo existen en su condición: presentes siempre, confundirían la recuperación tras
        # oclusión o salida con la ambigüedad entre objetos iguales.
        distractores = None
        if condicion == "distractores":
            cruce = np.clip((avance - 0.15) / 0.7, 0.0, 1.0)
            x = sentido * (-0.26 + 0.52 * cruce)
            distractores = np.array([[x, objetivo[1] - 0.085], [-x, objetivo[1] + 0.095]])

        pantalla = None
        if condicion == "cruce":
            lado = dificultad["cruce_semirrecorrido"]
            # De -lado a +lado: el gemelo hace el camino contrario por la otra profundidad.
            x = sentido * lado * (2 * _rampa(avance, *TRAMO_CRUCE) - 1)
            profundidad = sentido * dificultad["cruce_separacion"] / 2  # según la semilla, delante o detrás
            gemelo = np.array([base[0] - x, base[1] - profundidad])
            objetivo = np.array([base[0] + x, base[1] + profundidad])
            distractores = gemelo[None, :]
        if condicion == "oculto":
            # En sentido contrario al desplazamiento de la vista: en el mismo, ambos casi se anularían.
            paso = -sentido * dificultad["oculto_desplazamiento"]
            objetivo = objetivo + np.array([paso * _rampa(avance, *MOVIMIENTO_OCULTO), 0.0])
            presencia = _rampa(avance, *PANTALLA_ENTRA) * (1 - _rampa(avance, *PANTALLA_SALE))
            if presencia > 0:
                # Centrada entre el punto de partida y el de llegada: no delata dónde está el objetivo.
                diana = np.array([base[0] + paso / 2, base[1], ALTURA_MIRA])
                centro = diana + FRACCION_CAMARA_BARRA * (camara - diana)
                pantalla = centro - np.array([sentido * RECORRIDO_PANTALLA * (1 - presencia), 0.0, 0.0])

        barra = None
        if condicion == "oclusion" and 0.2 < avance < 0.8:
            diana = np.array([objetivo[0], objetivo[1], ALTURA_MIRA])
            centro = diana + FRACCION_CAMARA_BARRA * (camara - diana)
            # Recorre el eje de visión de lado a lado, deteniéndose delante del objetivo.
            u = (avance - 0.2) / 0.6
            desplazamiento = np.sign(u - 0.5) * (abs(2 * u - 1) ** 3)
            barra = centro + np.array([sentido * RECORRIDO_BARRA * desplazamiento, 0.0, 0.0])

        luz = 1.0
        if condicion == "luz":
            luz = 1.0 - CAIDA_LUZ * _pulso(avance, 0.2, 0.8)

        guion.append(Instante(camara, mira, objetivo, distractores, barra, luz, pantalla))
    return guion
