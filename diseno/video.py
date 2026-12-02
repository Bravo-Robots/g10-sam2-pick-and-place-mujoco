"""Compone la demostración reproducible de las dos células en 1080p."""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

RESOLUCION = (1920, 1080)
FONDO = "#111921"
TEXTO = "#edf4f6"
ACENTO = "#79e2c4"
TENUE = "#adbfcc"
FUENTES = Path("/usr/share/fonts/truetype/dejavu")


def fuente(tamano: int, negrita: bool = False) -> ImageFont.FreeTypeFont:
    """Abre la fuente del rótulo."""
    nombre = "DejaVuSans-Bold.ttf" if negrita else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FUENTES / nombre), tamano)


def diapositiva(rotulo: str, titulo: str, nota: str) -> Image.Image:
    """Crea un fondo con título y contexto de la evidencia."""
    imagen = Image.new("RGB", RESOLUCION, FONDO)
    dibujo = ImageDraw.Draw(imagen)
    dibujo.text((56, 44), rotulo, font=fuente(28, True), fill=ACENTO)
    dibujo.text((56, 97), titulo, font=fuente(57, True), fill=TEXTO)
    dibujo.text((56, 978), nota, font=fuente(29), fill=TENUE)
    return imagen


def colocar(lienzo: Image.Image, ruta: Path, posicion: tuple[int, int], limite: tuple[int, int]) -> None:
    """Encaja una imagen centrada en el rectángulo indicado."""
    with Image.open(ruta) as original:
        imagen = original.convert("RGB")
    imagen.thumbnail(limite, Image.Resampling.LANCZOS)
    x, y = posicion
    lienzo.paste(imagen, (x + (limite[0] - imagen.width) // 2, y + (limite[1] - imagen.height) // 2))


def ffmpeg(*args: str | Path) -> None:
    """Ejecuta FFmpeg y hace visible cualquier fallo."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def armar(fuentes: Path, diseno: Path, destino: Path) -> None:
    """Edita los renders, los dos ciclos y las máscaras de tres seguidores."""
    formato = ["-c:v", "libx264", "-threads", "4", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p"]
    with TemporaryDirectory(prefix="g10-video-") as temporal:
        carpeta = Path(temporal)
        segmentos = []

        def plano(lienzo: Image.Image, segundos: int = 4, clip: Path | None = None) -> None:
            numero = len(segmentos)
            imagen = carpeta / f"{numero}.png"
            video = carpeta / f"{numero}.mp4"
            lienzo.save(imagen)
            if clip is None:
                ffmpeg("-loop", "1", "-framerate", "30", "-i", imagen, "-t", str(segundos), *formato, video)
            else:
                capa = "[0:v]fps=30,scale=1808:678[c];[1:v][c]overlay=56:208:shortest=1"
                ffmpeg(
                    "-i",
                    clip,
                    "-loop",
                    "1",
                    "-framerate",
                    "30",
                    "-i",
                    imagen,
                    "-filter_complex_threads",
                    "2",
                    "-filter_complex",
                    capa,
                    *formato,
                    video,
                )
            segmentos.append(video)

        nombres = {"so101": "SO-101", "openarm": "OpenArm v2"}
        apertura = diapositiva(
            "G10 · DISEÑO DE LA CÉLULA",
            "Manipulación guiada por SAM 2.1",
            "Renders de Blender · Mallas de referencia, bancada de 500 × 380 mm y cámara cenital",
        )
        portada = ImageDraw.Draw(apertura)
        for i, (clave, nombre) in enumerate(nombres.items()):
            x = 56 + 924 * i
            portada.text((x, 197), nombre, font=fuente(32, True), fill=TEXTO)
            colocar(apertura, diseno / f"G10_{clave}_render.png", (x, 245), (884, 663))
        plano(apertura)

        for clave, nombre in nombres.items():
            caso = fuentes / clave / "azul"
            resultado = json.loads((caso / "resultado.json").read_text())
            altura = resultado["elevacion_mm"]
            error = resultado["error_deposito_mm"]
            plano(
                diapositiva(
                    "SIMULACIÓN MUJOCO",
                    f"{nombre} · Recogida y depósito",
                    f"Pieza azul · Elevación de {altura:g} mm · Error de depósito de {error:g} mm",
                ),
                clip=caso / "ciclo.mp4",
            )
            tiempo_comparativa = resultado["tiempo_comparativa_s"]
            visual = diapositiva(
                "SEGUIMIENTO EN SIMULACIÓN",
                f"{nombre} · La misma cámara, tres métodos",
                f"Fotograma a los {tiempo_comparativa:g} s · Los tres métodos parten de la máscara del mismo clic",
            )
            colocar(visual, caso / "comparativa.png", (56, 266), (1808, 535))
            plano(visual)

        lista = carpeta / "segmentos.txt"
        lista.write_text("".join(f"file '{segmento.name}'\n" for segmento in segmentos), encoding="utf-8")
        ffmpeg("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", "-movflags", "+faststart", destino)


def main() -> None:
    """Lee las rutas de las grabaciones, renders y vídeo de salida."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ciclos", type=Path)
    parser.add_argument("renders", type=Path)
    parser.add_argument("destino", type=Path)
    args = parser.parse_args()
    armar(args.ciclos, args.renders, args.destino)


if __name__ == "__main__":
    main()
