"""Carga y valida la configuración del estudio desde ``config/estudio.toml``."""

import tomllib
from pathlib import Path

RUTA_PREDETERMINADA = Path(__file__).resolve().parent.parent / "config" / "estudio.toml"
SECCIONES = ("imagen", "secuencia", "semillas", "diseno", "metricas", "estadistica", "dificultad")


def cargar(ruta: Path | None = None) -> dict:
    """Lee la configuración y comprueba que se puede usar.

    Args:
        ruta: fichero TOML; por defecto, el del repositorio.

    Returns:
        Diccionario con una entrada por sección.

    Raises:
        ValueError: si falta una sección o los bloques de semillas se solapan.
    """
    ruta = ruta or RUTA_PREDETERMINADA
    with ruta.open("rb") as fichero:
        datos = tomllib.load(fichero)
    ausentes = [s for s in SECCIONES if s not in datos]
    if ausentes:
        raise ValueError(f"Faltan secciones en {ruta}: {', '.join(ausentes)}")
    bloques = [semillas(datos, confirmatorio=valor) for valor in (False, True)]
    if set(bloques[0]) & set(bloques[1]):
        raise ValueError("Las semillas de desarrollo y confirmatorias se solapan")
    return datos


def semillas(config: dict, confirmatorio: bool = False) -> range:
    """Semillas de un bloque.

    Args:
        config: configuración cargada.
        confirmatorio: ``True`` para las reservadas al estudio final.
    """
    bloque = "confirmatorio" if confirmatorio else "desarrollo"
    inicio = config["semillas"][bloque]
    return range(inicio, inicio + config["diseno"][f"secuencias_{bloque}"])
