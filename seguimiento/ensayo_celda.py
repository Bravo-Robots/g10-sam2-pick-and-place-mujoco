"""Barrido reproducible de percepción visual y contacto para los dos brazos."""

import argparse
import csv
import hashlib
import json
import platform
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from time import perf_counter

import cv2
import mujoco as mj
import numpy as np
from scipy.spatial.transform import Rotation

from .manipulacion import MODELOS, PADS, PIEZAS, Celda, puntuar_ciclo
from .metricas import _contorno, iou, resumir
from .seguidores import Color, Estatico, Flujo, Seguidor

CONDICIONES = ("nominal", "luz_baja", "ruido", "gemelo", "combinado")
AREA_VISIBLE = 60
RAIZ = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Toma:
    """Imagen emparejada, verdad de ambas piezas y tiempo simulado."""

    tiempo: float
    fase: str
    rgb: np.ndarray
    gemelo: np.ndarray
    verdad: dict[str, np.ndarray]


@dataclass(frozen=True)
class Pose:
    """Perturbación del cubo en metros y grados."""

    dx: float
    dy: float
    giro: float
    friccion: float


def _preparar(celda: Celda, objetivo: str, pose: Pose) -> np.ndarray:
    celda.reiniciar()
    cuerpo = celda.modelo.body(objetivo)
    direccion = int(celda.modelo.jnt_qposadr[int(cuerpo.jntadr[0])])
    celda.datos.qpos[direccion : direccion + 2] += [pose.dx, pose.dy]
    giro = Rotation.from_euler("z", pose.giro, degrees=True)
    celda.datos.qpos[direccion + 3 : direccion + 7] = giro.as_quat(scalar_first=True)
    for nombre in (*PADS, objetivo):
        celda.modelo.geom(nombre).friction[0] = pose.friccion
    otro = next(pieza for pieza in PIEZAS if pieza != objetivo)
    celda.modelo.geom(otro).friction[0] = 1.0
    mj.mj_forward(celda.modelo, celda.datos)
    return celda.datos.body(objetivo).xpos[:2].copy()


def _ciclo(celda: Celda, pieza: str, xy: np.ndarray) -> dict:
    inicio = {nombre: celda.datos.body(nombre).xpos.copy() for nombre in PIEZAS}
    try:
        muestras = list(celda.ciclo(xy, cada=25))
    except ValueError as error:
        return {"exito": False, "fallo": "planificacion", "detalle": str(error)}
    notas = puntuar_ciclo(pieza, inicio, muestras)
    notas["fallo"] = next(
        (
            nombre
            for nombre, bien in (
                ("agarre", notas["contacto_ambos_dedos"]),
                ("elevacion", notas["elevacion_mm"] >= 25),
                ("pieza_vecina", notas["movimiento_otra_pieza_mm"] <= 2),
                ("deposito", notas["apoyada"] and notas["liberada"] and notas["error_deposito_mm"] <= 12),
            )
            if not bien
        ),
        "",
    )
    return notas


def contacto(salida: Path) -> None:
    """Ejecuta el factorial de contacto con coordenadas de recogida exactas."""
    filas = []
    for robot, modelo in MODELOS.items():
        celda = Celda(RAIZ / modelo, robot)
        try:
            for pieza, (dx, dy), giro, friccion in product(
                PIEZAS, ((0, 0), (4, -3), (-4, 3)), (-8, 0, 8), (0.65, 1.0, 1.30)
            ):
                pos = _preparar(celda, pieza, Pose(dx / 1000, dy / 1000, giro, friccion))
                filas.append(
                    {"robot": robot, "pieza": pieza, "dx_mm": dx, "dy_mm": dy, "giro_deg": giro, "friccion": friccion}
                    | _ciclo(celda, pieza, pos)
                )
        finally:
            celda.cerrar()
        print(f"Contacto: {robot} terminado", flush=True)
    _csv(salida / "contacto.csv", filas)


def _capturar(celda: Celda, objetivo: str, pos: np.ndarray) -> list[Toma]:
    otro = next(pieza for pieza in PIEZAS if pieza != objetivo)
    geo = celda.modelo.geom(otro)
    color_original = geo.rgba.copy()

    def toma(tiempo: float, fase: str) -> Toma:
        original = celda.imagen()
        geo.rgba[:] = celda.modelo.geom(objetivo).rgba
        igual = celda.imagen()
        geo.rgba[:] = color_original
        return Toma(tiempo, fase, original, igual, celda.mascaras_referencia())

    fotos = [toma(0, "Selección")]
    for muestra in celda.ciclo(pos, cada=25):
        t = round(muestra.tiempo, 3)
        if t % 0.5 == 0:
            fotos.append(toma(t, muestra.fase))
    assert len(fotos) == 23 and fotos[-1].tiempo == 11
    return fotos


def _imagen(foto: Toma, condicion: str, rng: np.random.Generator) -> np.ndarray:
    origen = foto.gemelo if condicion in {"gemelo", "combinado"} else foto.rgb
    if condicion in {"nominal", "gemelo"}:
        return origen
    imagen = origen.astype(np.float32)
    if condicion in {"luz_baja", "combinado"}:
        imagen *= 0.38
    if condicion in {"ruido", "combinado"}:
        imagen += rng.normal(0, 14, imagen.shape)
    return np.clip(imagen, 0, 255).astype(np.uint8)


def _clic(verdad: np.ndarray, dx: int, dy: int) -> tuple[int, int]:
    y, x = np.nonzero(verdad)
    cerca = int(np.argmin((x - x.mean() - dx) ** 2 + (y - y.mean() - dy) ** 2))
    return int(x[cerca]), int(y[cerca])


def _f(pred: np.ndarray, verdad: np.ndarray) -> float:
    p, v = _contorno(pred), _contorno(verdad)
    if not p.any() or not v.any():
        return 0.0
    dp = cv2.distanceTransform((~p).astype("uint8"), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    dv = cv2.distanceTransform((~v).astype("uint8"), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    precision, recuerdo = (dv[p] <= 6).mean(), (dp[v] <= 6).mean()
    return float(2 * precision * recuerdo / (precision + recuerdo)) if precision + recuerdo else 0.0


def _medir(pred: np.ndarray, toma: Toma, objetivo: str, ms: float) -> dict:
    verdad = toma.verdad[objetivo]
    otra = next(v for k, v in toma.verdad.items() if k != objetivo)
    area = int(verdad.sum())
    j = iou(pred, verdad)
    otro_j = iou(pred, otra)
    return {
        "t_s": toma.tiempo,
        "fase": toma.fase,
        "area_verdad": area,
        "area_pred": int(pred.sum()),
        "j": j,
        "f": _f(pred, verdad) if area >= AREA_VISIBLE else None,
        "j_otra": otro_j,
        "intercambio": bool(otra.any() and otro_j >= 0.5 and otro_j > j),
        "latencia_ms": ms,
    }


def _seguir(
    sig: Seguidor, fotos: Sequence[Toma], imagenes: Sequence[np.ndarray], objetivo: str
) -> tuple[list[dict], np.ndarray]:
    registros = []
    for foto, imagen in zip(fotos, imagenes, strict=True):
        t = perf_counter()
        mascara = sig.actualizar(imagen)
        registros.append(_medir(mascara, foto, objetivo, (perf_counter() - t) * 1000))
    return registros, mascara


def _resumen(traza: list[dict]) -> dict:
    resumen = resumir(
        [r["j"] for r in traza],
        [r["area_verdad"] for r in traza],
        [r["area_pred"] for r in traza],
        AREA_VISIBLE,
        0.1,
        0.5,
    )
    contornos = [r["f"] for r in traza if r["f"] is not None]
    resumen["f_visible"] = float(np.mean(contornos)) if contornos else None
    resumen["jf_visible"] = (resumen["iou_visible"] + resumen["f_visible"]) / 2 if contornos else None
    resumen["intercambios"] = sum(r["intercambio"] for r in traza)
    resumen["j_final"] = traza[-1]["j"] if traza[-1]["area_verdad"] >= AREA_VISIBLE else None
    resumen["latencia_mediana_ms"] = float(np.median([r["latencia_ms"] for r in traza]))
    resumen["latencia_p95_ms"] = float(np.percentile([r["latencia_ms"] for r in traza], 95))
    return resumen


def _integrar(celda: Celda, pieza: str, pose: Pose, mascara: np.ndarray, clic: tuple[int, int]) -> dict:
    x, y = clic
    filas, columnas = np.nonzero(mascara)
    if not mascara[y, x] or not 750 <= len(filas) <= 4600:
        return {"exito": False, "fallo": "seleccion"}
    xy_real = _preparar(celda, pieza, pose)
    xy = celda.pixel_a_banco(float(columnas.mean()), float(filas.mean()))
    proyeccion = {"error_xy_mm": float(np.linalg.norm(xy - xy_real) * 1000)}
    if not (0.045 <= xy[0] <= 0.115 and -0.02 <= xy[1] <= 0.107):
        return proyeccion | {"exito": False, "fallo": "fuera_zona"}
    return proyeccion | _ciclo(celda, pieza, xy)


def _guardar_vista(ruta: Path, imagen: np.ndarray, verdad: np.ndarray, mascara: np.ndarray) -> None:
    par = []
    for m in (verdad, mascara):
        vista = imagen.copy()
        vista[m] = (vista[m].astype("float32") * 0.55 + np.array([45, 217, 180]) * 0.45).astype("uint8")
        par.append(vista)
    cv2.imwrite(str(ruta), cv2.cvtColor(np.hstack(par), cv2.COLOR_RGB2BGR))


def video(salida: Path, dispositivo: str) -> None:
    """Ejecuta tratamientos de vídeo, ablaciones y sus ciclos con clic."""
    import torch

    from .seleccion_sam2 import SeleccionSam2

    sam = SeleccionSam2(dispositivo)
    caliente = np.zeros((480, 640, 3), dtype="uint8")
    caliente[200:280, 290:350] = (225, 40, 20)
    sam.seleccionar(caliente, 320, 240)
    sam.actualizar(caliente)
    if dispositivo == "cuda":
        torch.cuda.reset_peak_memory_stats()
    integracion, secuencias, fotogramas = [], [], []
    mosaicos = salida / "mosaicos"
    mosaicos.mkdir(exist_ok=True)
    for robot, ruta in MODELOS.items():
        celda = Celda(RAIZ / ruta, robot)
        try:
            for pieza, indice in product(PIEZAS, (0, 1)):
                pose = (Pose(-0.003, 0.002, -5, 1.30), Pose(0.003, -0.002, 5, 1.30))[indice]
                bloque = f"{robot}_{pieza}_{indice}"
                pos = _preparar(celda, pieza, pose)
                fotos = _capturar(celda, pieza, pos)
                inicial = fotos[0].verdad[pieza]
                clic = _clic(inicial, (3, -3)[indice], (-2, 2)[indice])
                semilla = 20261202 + len(integracion) // len(CONDICIONES)

                for condicion in CONDICIONES:
                    rng = np.random.default_rng(semilla)
                    imagenes = [_imagen(t, condicion, rng) for t in fotos]
                    t = perf_counter()
                    mascara = sam.seleccionar(imagenes[0], *clic)
                    ms_clic = (perf_counter() - t) * 1000
                    claves = {"bloque": bloque, "robot": robot, "pieza": pieza, "pose": indice, "condicion": condicion}
                    integracion.append(
                        claves
                        | {
                            "semilla_ruido": semilla,
                            "clic_x": clic[0],
                            "clic_y": clic[1],
                            "j_inicial": iou(mascara, inicial),
                            "clic_ms": ms_clic,
                        }
                        | _integrar(celda, pieza, pose, mascara, clic)
                    )
                    rastros = {}
                    for seguidor in (sam, Color(), Flujo(), Estatico()):
                        if seguidor is not sam:
                            seguidor.iniciar(imagenes[0], mascara)
                        rastro, ultima = _seguir(seguidor, fotos[1:], imagenes[1:], pieza)
                        rastros[seguidor.nombre] = rastro
                        if seguidor is sam:
                            _guardar_vista(
                                mosaicos / f"{bloque}_{condicion}.jpg", imagenes[-1], fotos[-1].verdad[pieza], ultima
                            )
                    if condicion == "nominal":
                        rastros["sam2_2hz_comun"] = [f for f in rastros["sam2"] if f["t_s"] % 1 == 0]
                        sam.iniciar(imagenes[0], inicial)
                        rastros["sam2_mascara_real"], _ = _seguir(sam, fotos[1:], imagenes[1:], pieza)
                        sam.seleccionar(imagenes[0], *_clic(inicial, 12, 0))
                        rastros["sam2_clic_lateral"], _ = _seguir(sam, fotos[1:], imagenes[1:], pieza)
                        sam.seleccionar(imagenes[0], *clic)
                        rastros["sam2_1hz"], _ = _seguir(sam, fotos[2::2], imagenes[2::2], pieza)
                    for metodo, rastro in rastros.items():
                        campo = claves | {"metodo": metodo}
                        secuencias.append(campo | _resumen(rastro))
                        fotogramas.extend(campo | registro for registro in rastro)
                print(f"Vídeo: {bloque} terminado", flush=True)
        finally:
            celda.cerrar()
    _csv(salida / "integracion.csv", integracion)
    _csv(salida / "secuencias.csv", secuencias)
    _csv(salida / "fotogramas.csv", fotogramas)
    metadata = {
        "dispositivo": dispositivo,
        "torch": torch.__version__,
        "python": platform.python_version(),
        "mujoco": mj.__version__,
        "opencv": cv2.__version__,
        "numpy": np.__version__,
        "gpu": torch.cuda.get_device_name() if dispositivo == "cuda" else None,
        "memoria_pico_mib": torch.cuda.max_memory_allocated() / 2**20 if dispositivo == "cuda" else None,
        "sha256": {
            str(r): hashlib.sha256((RAIZ / r).read_bytes()).hexdigest()
            for r in (
                Path("docs/protocolo-celda.md"),
                Path("seguimiento/ensayo_celda.py"),
                Path("seguimiento/manipulacion.py"),
                Path("seguimiento/seguidor_sam2.py"),
                Path("seguimiento/seleccion_sam2.py"),
                Path("seguimiento/bancada.py"),
                *MODELOS.values(),
            )
        },
    }
    (salida / "entorno.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _csv(ruta: Path, filas: list[dict]) -> None:
    claves = list(dict.fromkeys(k for fila in filas for k in fila))
    with ruta.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=claves)
        escritor.writeheader()
        escritor.writerows(filas)


def main() -> None:
    """Selecciona un barrido y escribe la evidencia en la ruta indicada."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bloque", choices=("contacto", "video"))
    parser.add_argument("salida", type=Path)
    parser.add_argument("--dispositivo", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args()
    args.salida.mkdir(parents=True, exist_ok=True)
    cv2.setNumThreads(1)
    if args.bloque == "contacto":
        contacto(args.salida)
    else:
        video(args.salida, args.dispositivo)


if __name__ == "__main__":
    main()
