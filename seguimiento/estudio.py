"""Estudio confirmatorio: congelado, ejecución reanudable e informe.

Antes de medir se anotan las huellas del protocolo, la configuración y el código en
``docs/congelado.json``. La ejecución se niega a empezar o a continuar si alguna ha
cambiado. Cada secuencia terminada se guarda al momento, así que una interrupción no
obliga a repetir lo hecho ni permite elegir qué secuencias conservar.
"""

import datetime
import hashlib
import json
import subprocess
from collections.abc import Callable
from pathlib import Path

from . import __version__, escena, evaluacion
from .config import semillas
from .guion import CONDICIONES
from .seguidores import DISPONIBLES, crear

CONGELADOS = (
    "config/estudio.toml",
    "docs/protocolo.md",
    "requirements.txt",
    "requirements-sam2.txt",
    "seguimiento/__init__.py",
    "seguimiento/config.py",
    "seguimiento/escena.py",
    "seguimiento/estudio.py",
    "seguimiento/evaluacion.py",
    "seguimiento/guion.py",
    "seguimiento/metricas.py",
    "seguimiento/seguidor_sam2.py",
    "seguimiento/seguidores.py",
)
CONGELADO = Path("docs/congelado.json")
PARCIAL = Path("salidas/estudio-parcial.jsonl")
RESULTADOS = Path("docs/evidencia/confirmatorio/estudio.json")


class ProtocoloError(RuntimeError):
    """El estudio no puede ejecutarse sin romper el protocolo."""


def huellas(raiz: Path) -> dict[str, str]:
    """SHA-256 de cada fichero congelado, sin depender del tipo de salto de línea."""
    return {
        nombre: hashlib.sha256((raiz / nombre).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for nombre in CONGELADOS
    }


def congelar(raiz: Path) -> str:
    """Escribe las huellas actuales. No sobrescribe un congelado existente.

    Raises:
        ProtocoloError: si ya hay un congelado.
    """
    destino = raiz / CONGELADO
    if destino.exists():
        raise ProtocoloError(f"Ya existe {destino}; cambiarlo exige anotar antes la razón en docs/decisiones.md")
    datos = {"fecha": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "huellas": huellas(raiz)}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes((json.dumps(datos, indent=1) + "\n").encode("utf-8"))
    return f"Protocolo congelado en {destino}"


def verificar(raiz: Path) -> str:
    """Comprueba que nada congelado ha cambiado y devuelve una huella del conjunto.

    Raises:
        ProtocoloError: si falta el congelado o algún fichero es distinto.
    """
    ruta = raiz / CONGELADO
    if not ruta.is_file():
        raise ProtocoloError("El protocolo no está congelado: ejecuta antes la orden congelar")
    anotadas = json.loads(ruta.read_text(encoding="utf-8"))["huellas"]
    actuales = huellas(raiz)
    distintos = sorted(n for n in set(anotadas) | set(actuales) if anotadas.get(n) != actuales.get(n))
    if distintos:
        raise ProtocoloError(f"Han cambiado ficheros congelados: {', '.join(distintos)}")
    return hashlib.sha256(json.dumps(actuales, sort_keys=True).encode()).hexdigest()


def _salida(orden: list[str], raiz: Path) -> str | None:
    """Salida de una orden externa, o ``None`` si no está disponible o falla."""
    try:
        return subprocess.run(orden, cwd=raiz, capture_output=True, text=True, check=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _carga_gpu(raiz: Path) -> str | None:
    """Memoria usada y uso de la GPU en este instante, para interpretar las latencias."""
    return _salida(["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader"], raiz)


def recorrer(
    parcial: Path,
    huella: str,
    tareas: list[tuple[str, int]],
    evaluar: Callable[[str, int], dict],
    progreso: Callable[[str], None],
) -> list[dict]:
    """Evalúa las tareas pendientes, guardando cada una al terminar.

    Args:
        parcial: fichero JSON Lines; la primera línea identifica el congelado.
        huella: huella devuelta por :func:`verificar`.
        tareas: parejas (condición, semilla).
        evaluar: devuelve el registro de una tarea.
        progreso: recibe un mensaje por tarea terminada.

    Returns:
        Un registro por tarea, en el orden de ``tareas``.

    Raises:
        ProtocoloError: si el fichero parcial procede de otro congelado.
    """
    hechas: dict[tuple[str, int], dict] = {}
    if parcial.is_file():
        texto = parcial.read_text(encoding="utf-8")
        # Una interrupción puede dejar la última línea a medias: solo valen las completas.
        completas = texto[: texto.rfind("\n") + 1].splitlines()
        if completas and json.loads(completas[0]).get("huella") != huella:
            raise ProtocoloError(f"{parcial} procede de otro congelado; no se mezclan resultados")
        hechas = {(r["condicion"], r["semilla"]): r for r in map(json.loads, completas[1:])}
        parcial.write_bytes("".join(f"{linea}\n" for linea in completas).encode("utf-8"))
    if not parcial.is_file() or parcial.stat().st_size == 0:
        parcial.parent.mkdir(parents=True, exist_ok=True)
        parcial.write_bytes((json.dumps({"huella": huella}) + "\n").encode("utf-8"))

    for numero, (condicion, semilla) in enumerate(tareas, start=1):
        if (condicion, semilla) in hechas:
            continue
        registro = {"condicion": condicion, "semilla": semilla, **evaluar(condicion, semilla)}
        with parcial.open("a", encoding="utf-8", newline="\n") as fichero:
            fichero.write(json.dumps(registro, ensure_ascii=False) + "\n")
        hechas[condicion, semilla] = registro
        progreso(f"{numero}/{len(tareas)} {condicion} · semilla {semilla}")
    return [hechas[tarea] for tarea in tareas]


def ejecutar(config: dict, raiz: Path, progreso: Callable[[str], None] = lambda _: None) -> dict:
    """Ejecuta o reanuda el estudio completo y escribe el informe.

    Args:
        config: configuración cargada, la congelada.
        raiz: raíz del repositorio.
        progreso: recibe un mensaje por secuencia.

    Raises:
        ProtocoloError: si el protocolo no está congelado o ha cambiado.
    """
    huella = verificar(raiz)
    nombres = list(DISPONIBLES)
    tareas = [(c, s) for c in CONDICIONES for s in semillas(config, confirmatorio=True)]
    commit = _salida(["git", "rev-parse", "HEAD"], raiz)
    carga_inicial = _carga_gpu(raiz)

    def evaluar(condicion: str, semilla: int) -> dict:
        verificar(raiz)  # un cambio a mitad del estudio lo detiene
        seguidores = evaluacion.evaluar_secuencia(
            escena.secuencia(semilla, condicion, config), nombres, config["metricas"]
        )
        modelos = {n: datos for n in nombres if (datos := crear(n).informe())}
        return {"seguidores": seguidores, "modelos": modelos}

    registros = recorrer(raiz / PARCIAL, huella, tareas, evaluar, progreso)
    modelos: dict = {}
    for registro in registros:
        for nombre, datos in registro.pop("modelos", {}).items():
            previa = modelos.get(nombre, {}).get("memoria_maxima_mib", 0)
            modelos[nombre] = {**datos, "memoria_maxima_mib": max(previa, datos.get("memoria_maxima_mib", 0))}
    comparaciones = evaluacion.comparar(registros, nombres, config["estadistica"])
    informe = {
        "bloque": "confirmatorio",
        "version": __version__,
        "huella_protocolo": huella,
        "commit": commit,
        "terminado": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "equipo": evaluacion.equipo(),
        "carga_gpu_al_empezar_y_terminar": [carga_inicial, _carga_gpu(raiz)],
        "config": config,
        "modelos": modelos,
        "secuencias": registros,
        "resumen": evaluacion.agregar(registros, nombres, config["estadistica"]),
        "comparaciones": comparaciones,
        "veredictos": evaluacion.veredictos(comparaciones),
    }
    destino = raiz / RESULTADOS
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes((json.dumps(informe, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return informe
