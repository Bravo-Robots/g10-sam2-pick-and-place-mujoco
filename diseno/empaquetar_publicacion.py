"""Genera los archivos de publicación de GitHub y del dataset de G10."""

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

RAIZ = Path(__file__).resolve().parents[1]
VERSION = "0.3.2"
EVIDENCIA = RAIZ / "docs/evidencia/publicacion"
RESERVADO = RAIZ / "docs/evidencia/reservado"
CIERRE = RAIZ / "docs/evidencia/cierre"
ABLACION = RAIZ / "docs/evidencia/ablacion"
TABLAS = {
    "contacto.csv": (EVIDENCIA / "datos/contacto.csv", 108),
    "limites.csv": (EVIDENCIA / "datos/limites.csv", 24),
    "integracion.csv": (EVIDENCIA / "datos/integracion.csv", 40),
    "secuencias.csv": (EVIDENCIA / "datos/secuencias.csv", 192),
    "fotogramas.csv": (EVIDENCIA / "datos/fotogramas.csv", 4048),
    "verificacion_visual.csv": (EVIDENCIA / "datos/verificacion_visual.csv", 4),
    "correccion-xy.csv": (RAIZ / "docs/evidencia/correccion/resultados.csv", 104),
    "apertura-reducida.csv": (RAIZ / "docs/evidencia/correccion/apertura-reducida.csv", 252),
    "recuperacion-reservada.csv": (RESERVADO / "resultados.csv", 56),
    "recuperacion-regresion.csv": (CIERRE / "regresion.csv", 56),
    "recuperacion-nuevos.csv": (CIERRE / "nuevos.csv", 48),
    "ablacion-control.csv": (ABLACION / "ciclos.csv", 208),
}


def _dataset(destino: Path, revision: str) -> Path:
    carpeta = destino / "G10_Hugging_Face"
    for subdir in ("data", "media", "documentacion", "licencias"):
        (carpeta / subdir).mkdir(parents=True, exist_ok=True)
    ficha = (RAIZ / "docs/ficha-hugging-face.md").read_text(encoding="utf-8")
    (carpeta / "README.md").write_text(ficha.replace("{{REVISION}}", revision), encoding="utf-8")
    copyfile(RAIZ / "LICENSE", carpeta / "LICENSE")

    for nombre, (ruta, esperado) in TABLAS.items():
        with ruta.open(encoding="utf-8", newline="") as fuente:
            if sum(1 for _ in csv.DictReader(fuente)) != esperado:
                raise ValueError(f"Número de filas inesperado en {ruta.name}.")
        copyfile(ruta, carpeta / "data" / nombre)

    canonico = RAIZ / "docs/evidencia/confirmatorio/estudio.json"
    estudio = json.loads(canonico.read_text(encoding="utf-8"))
    filas = [
        {"condicion": sec["condicion"], "semilla": sec["semilla"], "seguidor": metodo} | medidas
        for sec in estudio["secuencias"]
        for metodo, medidas in sec["seguidores"].items()
    ]
    if len(filas) != 1320:
        raise ValueError("Se esperaban 330 secuencias confirmatorias con cuatro métodos.")
    with (carpeta / "data/confirmatorio.csv").open("w", encoding="utf-8", newline="") as csv_destino:
        escritor = csv.DictWriter(csv_destino, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)

    copyfile(canonico, carpeta / "documentacion/estudio-confirmatorio.json")
    copyfile(EVIDENCIA / "informe-evaluacion-base.pdf", carpeta / "documentacion/informe-evaluacion-base.pdf")
    copyfile(EVIDENCIA / "datos/entorno.json", carpeta / "documentacion/entorno-evaluacion-base.json")
    for nombre in (
        "protocolo.md",
        "decisiones.md",
        "discusion.md",
        "protocolo-celda.md",
        "protocolo-limites.md",
        "correccion-preagarre.md",
        "apertura-recogida.md",
        "comprobacion-deposito.md",
        "protocolo-reservado.md",
        "resultados-reservados.md",
        "protocolo-cierre.md",
        "resultados-cierre.md",
        "protocolo-ablacion.md",
        "resultados-ablacion.md",
    ):
        contenido = (RAIZ / "docs" / nombre).read_text(encoding="utf-8")
        for cambio in (
            ("evidencia/confirmatorio/estudio.json", "estudio-confirmatorio.json"),
            ("evidencia/correccion/resultados.csv", "../data/correccion-xy.csv"),
            ("evidencia/correccion/apertura-reducida.csv", "../data/apertura-reducida.csv"),
            ("evidencia/publicacion/datos/verificacion_visual.csv", "../data/verificacion_visual.csv"),
            ("evidencia/reservado/resultados.csv", "../data/recuperacion-reservada.csv"),
            ("evidencia/reservado/so101-segundo-clic.mp4", "../media/so101-segundo-clic.mp4"),
            ("evidencia/reservado/openarm-segundo-clic.mp4", "../media/openarm-segundo-clic.mp4"),
            ("evidencia/cierre/regresion.csv", "../data/recuperacion-regresion.csv"),
            ("evidencia/cierre/nuevos.csv", "../data/recuperacion-nuevos.csv"),
            ("evidencia/ablacion/ciclos.csv", "../data/ablacion-control.csv"),
            ("evidencia/cierre/so101-confirmacion-deposito.mp4", "../media/so101-confirmacion-deposito.mp4"),
            ("evidencia/cierre/openarm-confirmacion-deposito.mp4", "../media/openarm-confirmacion-deposito.mp4"),
            (
                "../diseno/README.md#entorno-y-modelos",
                "https://github.com/david2526IA/sam2-robot-manipulation/blob/"
                + revision
                + "/diseno/README.md#entorno-y-modelos",
            ),
        ):
            contenido = contenido.replace(*cambio)
        (carpeta / "documentacion" / nombre).write_text(contenido, encoding="utf-8")
    for origen in (RESERVADO, CIERRE, ABLACION):
        registro = carpeta / "documentacion" / "evidencia" / origen.name
        registro.mkdir(parents=True, exist_ok=True)
        for ruta in origen.iterdir():
            if ruta.suffix == ".mp4":
                copyfile(ruta, carpeta / "media" / ruta.name)
            elif ruta.suffix != ".csv":
                copyfile(ruta, registro / ruta.name)
    for nombre in ("congelado.json", "evidencia/desarrollo/evaluacion.json", "evidencia/confirmatorio/iou.png"):
        original = RAIZ / "docs" / nombre
        copia = carpeta / "documentacion" / nombre
        copia.parent.mkdir(parents=True, exist_ok=True)
        copyfile(original, copia)
    for ruta in (EVIDENCIA / "media").iterdir():
        copyfile(ruta, carpeta / "media" / ruta.name)
    for nombre in ("Apache-2.0-SO-101.txt", "Apache-2.0-OpenArm.txt", "SO-101.cff"):
        copyfile(RAIZ / "docs/licencias" / nombre, carpeta / "licencias" / nombre)

    comprimido = destino / f"G10_Hugging_Face_v{VERSION}.zip"
    with ZipFile(comprimido, "w", ZIP_DEFLATED) as zip_destino:
        for ruta in sorted(carpeta.rglob("*")):
            if ruta.is_file():
                zip_destino.write(ruta, ruta.relative_to(carpeta).as_posix())
    return comprimido


def _bravo(personal: Path, destino: Path) -> None:
    with ZipFile(personal) as origen, ZipFile(destino, "w", ZIP_DEFLATED) as zip_destino:
        for entrada in origen.infolist():
            contenido = origen.read(entrada)
            if entrada.filename == "README.md":
                contenido = (
                    contenido.decode()
                    .replace(
                        "**Autor** · [David](https://github.com/david2526IA)",
                        "**Autor** · [Bravo Robots](https://github.com/Bravo-Robots)",
                    )
                    .encode()
                )
            elif entrada.filename == "CITATION.cff":
                contenido = (
                    contenido.decode()
                    .replace(
                        '  - name: "david2526IA"\n    alias: "david2526IA"',
                        '  - name: "Bravo Robots"',
                    )
                    .replace(
                        "https://github.com/david2526IA/sam2-robot-manipulation",
                        "https://github.com/Bravo-Robots/g10-sam2-pick-and-place-mujoco",
                    )
                    .encode()
                )
            zip_destino.writestr(entrada, contenido)


def _diseno(origen: Path, destino: Path) -> Path:
    paquete = destino / f"G10_Diseno_v{VERSION}.zip"
    with ZipFile(paquete, "w", ZIP_DEFLATED) as zip_destino:
        zip_destino.writestr(
            "LEEME.md",
            "# G10 · Diseño editable\n\n"
            "El archivo Blender contiene las dos escenas en metros. FreeCAD usa milímetros. "
            "Los STEP contienen los sólidos de la bancada y cada PNG muestra el render del conjunto. "
            "Las mallas de referencia que se muestran en las escenas conservan sus licencias.\n",
        )
        for nombre in (
            "G10_Celulas.blend",
            "G10_so101.FCStd",
            "G10_openarm.FCStd",
            "G10_so101_bancada.step",
            "G10_openarm_bancada.step",
            "G10_so101_render.png",
            "G10_openarm_render.png",
        ):
            zip_destino.write(origen / nombre, nombre)
        zip_destino.write(RAIZ / "LICENSE", "LICENSE")
        for nombre in ("Apache-2.0-SO-101.txt", "Apache-2.0-OpenArm.txt", "SO-101.cff"):
            zip_destino.write(RAIZ / "docs/licencias" / nombre, f"licencias/{nombre}")
    return paquete


def empaquetar(destino: Path, carpeta_diseno: Path | None = None) -> None:
    """Construye los paquetes, comprueba los ZIP y escribe sus sumas SHA-256."""
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=RAIZ, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=RAIZ):
        raise ValueError("La entrega debe generarse desde una revisión registrada y un árbol limpio.")
    destino.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="g10-", dir=destino) as temporal:
        preparacion = Path(temporal)
        personal = preparacion / f"G10_GitHub_David_v{VERSION}.zip"
        bravo = preparacion / f"G10_GitHub_Bravo_Robots_v{VERSION}.zip"
        subprocess.run(["git", "archive", "--format=zip", "--output", str(personal), revision], cwd=RAIZ, check=True)
        _bravo(personal, bravo)
        dataset = _dataset(preparacion, revision)
        archivos = [personal, bravo, dataset]
        if carpeta_diseno is not None:
            archivos.append(_diseno(carpeta_diseno, preparacion))
        sumas = []
        for ruta in archivos:
            with ZipFile(ruta) as zip_resultado:
                if zip_resultado.testzip():
                    raise ValueError(f"Archivo ZIP dañado: {ruta.name}")
            sumas.append(f"{hashlib.sha256(ruta.read_bytes()).hexdigest()}  {ruta.name}")
        manifiesto = preparacion / "SHA256SUMS.txt"
        manifiesto.write_text("\n".join(sumas) + "\n", encoding="utf-8")
        for ruta in (*archivos, manifiesto):
            ruta.replace(destino / ruta.name)
    print(f"Paquetes G10 v{VERSION} de {revision[:12]} en {destino}")


def main() -> None:
    """Lee la carpeta donde se prepararán las entregas locales."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("salida", type=Path)
    parser.add_argument("--diseno", type=Path, help="Carpeta con los ensamblajes y renders de Blender y FreeCAD")
    args = parser.parse_args()
    empaquetar(args.salida.resolve(), args.diseno)


if __name__ == "__main__":
    main()
