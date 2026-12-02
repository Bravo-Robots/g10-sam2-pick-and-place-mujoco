"""Sirve la demostración local o graba un ciclo reproducible sin navegador."""

import argparse
import base64
import json
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from math import hypot
from pathlib import Path
from shutil import copyfile
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import cv2
import numpy as np

from .demo import DESPLAZAMIENTO_TARDIO, TIEMPO_DESPLAZAMIENTO, Demo
from .manipulacion import MODELOS, ROBOTS

RAIZ = Path(__file__).resolve().parent
HOST = "127.0.0.1"


def _png(imagen: np.ndarray) -> bytes:
    return cv2.imencode(".png", cv2.cvtColor(imagen, cv2.COLOR_RGB2BGR))[1].tobytes()


def _desplazamiento(valores: object) -> tuple[float, float]:
    if (
        not isinstance(valores, (list, tuple))
        or len(valores) != 2
        or any(type(valor) not in (int, float) for valor in valores)
    ):
        raise ValueError("El desplazamiento debe indicar X e Y en milímetros.")
    dx, dy = valores
    if not hypot(dx, dy) <= 20:
        raise ValueError("El límite del desplazamiento de prueba es 20 mm.")
    return float(dx), float(dy)


def _servidor(demos: dict[str, Demo], salida: Path, puerto: int, inicial: str) -> HTTPServer:
    pagina = (RAIZ / "web.html").read_bytes()
    fotos = {}
    revisiones = {clave: uuid4().hex for clave in demos}
    for clave, demo in demos.items():
        for gemelos in (False, True):
            demo.celda.piezas_gemelas(gemelos)
            fotos[clave, gemelos] = _png(demo.celda.imagen())
        demo.celda.piezas_gemelas(False)

    class Peticion(BaseHTTPRequestHandler):
        def _enviar(self, datos: bytes, tipo: str, codigo: int = HTTPStatus.OK, *, revision: str | None = None) -> None:
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(datos)))
            self.send_header("Cache-Control", "no-store")
            if revision is not None:
                self.send_header("X-Revision-Escena", revision)
            self.end_headers()
            self.wfile.write(datos)

        def _json(self, datos: dict, codigo: int = HTTPStatus.OK) -> None:
            self._enviar(json.dumps(datos).encode("utf-8"), "application/json", codigo)

        def _local(self) -> bool:
            puerto_local = self.server.server_port
            permitidos = {f"{host}:{puerto_local}" for host in (HOST, "localhost")}
            if self.headers.get("Host") in permitidos:
                return True
            self.send_error(HTTPStatus.FORBIDDEN)
            return False

        def do_GET(self) -> None:  # noqa: N802
            """Muestra la interfaz, el banco o la grabación más reciente."""
            if not self._local():
                return
            url = urlsplit(self.path)
            ruta = url.path
            parametros = parse_qs(url.query)
            robot = parametros.get("robot", [inicial])[0]
            gemelos = parametros.get("gemelos", ["0"])[0] == "1"
            ciclo_id = parametros.get("ciclo", [""])[0]
            demo = demos.get(robot)
            if ruta == "/":
                self._enviar(pagina, "text/html; charset=utf-8")
            elif ruta == "/robots":
                self._json({"inicial": inicial, "robots": {clave: demos[clave].celda.robot.nombre for clave in demos}})
            elif ruta == "/banco.png" and (robot, gemelos) in fotos:
                self._enviar(fotos[robot, gemelos], "image/png", revision=revisiones[robot])
            elif ruta == "/recuperacion.png" and demo is not None and ciclo_id == demo.confirmacion_pendiente:
                self._enviar(_png(demo.celda.imagen()), "image/png")
            elif ruta == "/eventos.jsonl" and demo is not None and re.fullmatch(r"[a-f0-9]{32}", ciclo_id):
                fichero = salida / robot / "eventos" / f"{ciclo_id}.jsonl"
                if fichero.is_file():
                    self._enviar(fichero.read_bytes(), "application/x-ndjson; charset=utf-8")
                else:
                    self.send_error(HTTPStatus.NOT_FOUND)
            elif ruta == "/ciclo.mp4" and demo is not None:
                fichero = salida / robot / "ciclo.mp4"
                if "ciclo" in parametros:
                    if not re.fullmatch(r"[a-f0-9]{32}", ciclo_id):
                        self.send_error(HTTPStatus.NOT_FOUND)
                        return
                    fichero = salida / robot / "videos" / f"{ciclo_id}.mp4"
                if fichero.is_file():
                    self._enviar(fichero.read_bytes(), "video/mp4")
                else:
                    self.send_error(HTTPStatus.NOT_FOUND)
            else:
                self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            """Acepta un clic o ejecuta la trayectoria de la selección activa."""
            if not self._local():
                return
            if self.headers.get_content_type() != "application/json":
                self._json({"error": "Se esperaba una solicitud JSON."}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
                return
            actualizacion = {}
            try:
                longitud = int(self.headers.get("Content-Length", "0"))
                if not 0 < longitud <= 256:
                    raise ValueError("Solicitud fuera de los límites.")
                datos = json.loads(self.rfile.read(longitud))
                if not isinstance(datos, dict):
                    raise ValueError("Se esperaba un objeto JSON.")
                robot = datos.get("robot", inicial)
                if not isinstance(robot, str) or robot not in demos:
                    raise ValueError("El brazo elegido no está configurado.")
                if self.path not in ("/seleccion", "/ciclo", "/reiniciar"):
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                if datos.get("revision") != revisiones[robot]:
                    self._json({"error": "La escena cambió. Vuelve a seleccionar la pieza."}, HTTPStatus.CONFLICT)
                    return
                revisiones[robot] = uuid4().hex
                actualizacion = {"revision": revisiones[robot]}
                demo = demos[robot]
                if self.path == "/seleccion":
                    x, y = datos.get("x"), datos.get("y")
                    if type(x) is not int or type(y) is not int:
                        raise ValueError("El punto debe darse en píxeles enteros.")
                    confirmacion = datos.get("confirmacion")
                    gemelos = datos.get("gemelos", False)
                    if (confirmacion is not None and not isinstance(confirmacion, str)) or type(gemelos) is not bool:
                        raise ValueError("Selección de escena inválida.")
                    seleccion = demo.seleccionar(x, y, confirmacion=confirmacion, gemelos=gemelos)
                    self._json(
                        {
                            "seleccion": base64.b64encode(_png(seleccion.vista)).decode("ascii"),
                            "xy_mm": (seleccion.coordenadas * 1000).round(1).tolist(),
                        }
                        | actualizacion
                    )
                elif self.path == "/ciclo":
                    corregir = datos.get("corregir", False)
                    robusto = datos.get("robusto", False)
                    incidencia = datos.get("incidencia", "ninguna")
                    if type(corregir) is not bool or type(robusto) is not bool:
                        raise ValueError("Modo de corrección inválido.")
                    if incidencia not in ("ninguna", "tardia", "oculta", "gemelos"):
                        raise ValueError("Incidencia simulada desconocida.")
                    desplazamiento = _desplazamiento(datos.get("desplazamiento_mm", (0, 0)))
                    momento = DESPLAZAMIENTO_TARDIO if incidencia == "tardia" else TIEMPO_DESPLAZAMIENTO
                    destino = salida / robot
                    resultado = demo.ejecutar(
                        destino,
                        corregir=corregir,
                        desplazamiento_mm=desplazamiento,
                        robusto=robusto,
                        momento=momento,
                        ocluir_revision=incidencia in ("oculta", "gemelos"),
                    )
                    videos = destino / "videos"
                    videos.mkdir(exist_ok=True)
                    copyfile(destino / "ciclo.mp4", videos / f"{resultado['ciclo_id']}.mp4")
                    self._json(resultado | actualizacion)
                else:
                    demo.reiniciar()
                    self._json(actualizacion)
            except ValueError as error:
                self._json({"error": str(error)} | actualizacion, HTTPStatus.BAD_REQUEST)
            except (OSError, RuntimeError) as error:
                self.log_error("%s", error)
                self._json(
                    {"error": "No se pudo completar la simulación. Revisa la terminal."} | actualizacion,
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                )

    return HTTPServer((HOST, puerto), Peticion)


def main() -> None:
    """Lanza la web o graba un ciclo desde un punto dado."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", choices=tuple(ROBOTS), default="so101")
    parser.add_argument("--modelo", type=Path, help="Ruta MJCF para el brazo indicado por --robot")
    parser.add_argument("--dispositivo", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--salida", type=Path, default=Path("salidas/web"))
    parser.add_argument("--puerto", type=int, default=8765)
    parser.add_argument("--grabar", nargs=2, type=int, metavar=("X", "Y"))
    parser.add_argument("--corregir", action="store_true", help="Actualiza la consigna antes del agarre al grabar")
    parser.add_argument("--desplazar-mm", nargs=2, type=float, default=(0, 0), metavar=("DX", "DY"))
    args = parser.parse_args()
    try:
        desplazamiento = _desplazamiento(args.desplazar_mm)
    except ValueError as error:
        parser.error(str(error))
    if (args.corregir or any(desplazamiento)) and not args.grabar:
        parser.error("--corregir y --desplazar-mm se usan con --grabar")
    modelos = MODELOS | ({args.robot: args.modelo} if args.modelo else {})
    if not modelos[args.robot].is_file():
        parser.error(
            f"No se encontró el modelo {ROBOTS[args.robot].nombre} en {modelos[args.robot]}. Consulta el README."
        )
    demos = {}
    try:
        for clave, ruta in modelos.items():
            if ruta.is_file() and (clave == args.robot or not args.grabar):
                demos[clave] = Demo(ruta, args.dispositivo, clave)
        demo = demos[args.robot]
        if args.grabar:
            seleccion = demo.seleccionar(*args.grabar)
            resultado = demo.ejecutar(args.salida, corregir=args.corregir, desplazamiento_mm=desplazamiento)
            (args.salida / "seleccion.png").write_bytes(_png(seleccion.vista))
            print(
                json.dumps(
                    {clave: valor for clave, valor in resultado.items() if clave != "seguimiento"},
                    indent=2,
                    ensure_ascii=False,
                )
            )
            if not resultado["exito"]:
                parser.exit(1)
        else:
            with _servidor(demos, args.salida, args.puerto, args.robot) as servidor:
                print(f"Demostración G10 en http://{HOST}:{servidor.server_port}", flush=True)
                servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    finally:
        for demo in demos.values():
            demo.celda.cerrar()


if __name__ == "__main__":
    main()
