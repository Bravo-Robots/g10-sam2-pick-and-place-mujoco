"""Regresiones HTTP de selección, control y vinculación de grabaciones."""

import json
import unittest
from http.client import HTTPConnection
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import Mock
from uuid import uuid4

import numpy as np

if find_spec("scipy"):
    from seguimiento.web import _servidor


@unittest.skipUnless(find_spec("scipy"), "La extensión de manipulación necesita SciPy")
class WebPruebas(unittest.TestCase):
    """Prueba el protocolo HTTP con dos clientes y un simulador sustituible."""

    def setUp(self) -> None:
        """Arranca un servidor local con respuestas y vídeos distinguibles por clic."""
        temporal = TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.demo = Mock()
        self.demo.celda.imagen.return_value = np.zeros((10, 10, 3), dtype=np.uint8)
        self.demo.seleccionar.return_value.vista = self.demo.celda.imagen.return_value
        self.demo.seleccionar.return_value.coordenadas = np.array([0.071, 0.01])
        self.demo.celda.robot.nombre = "SO-101"
        self.demo.ejecutar.side_effect = self._grabar
        servidor = _servidor({"so101": self.demo}, Path(temporal.name), 0, "so101")
        hilo = Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        self.addCleanup(servidor.server_close)
        self.addCleanup(hilo.join)
        self.addCleanup(servidor.shutdown)
        hilo.start()
        self.a = HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
        self.b = HTTPConnection("127.0.0.1", servidor.server_port, timeout=5)
        self.addCleanup(self.a.close)
        self.addCleanup(self.b.close)

    def _grabar(self, destino: Path, **_opciones: object) -> dict:
        destino.mkdir(exist_ok=True, parents=True)
        x, _ = self.demo.seleccionar.call_args.args
        (destino / "ciclo.mp4").write_bytes(f"grabación del clic {x}".encode())
        return {"ciclo_id": uuid4().hex, "x": x}

    def _banco(self, cliente: HTTPConnection) -> str:
        cliente.request("GET", "/banco.png?robot=so101")
        respuesta = cliente.getresponse()
        respuesta.read()
        self.assertEqual(respuesta.status, 200)
        return respuesta.getheader("X-Revision-Escena")

    def _post(self, cliente: HTTPConnection, ruta: str, revision: str, **datos: object) -> tuple[int, dict]:
        cliente.request(
            "POST",
            ruta,
            json.dumps({"revision": revision, **datos}),
            {"Content-Type": "application/json"},
        )
        respuesta = cliente.getresponse()
        return respuesta.status, json.loads(respuesta.read())

    def test_revision_obsoleta_no_mueve_ni_reinicia(self) -> None:
        """Una pestaña desactualizada no consume la pieza marcada en otra."""
        a, b = self._banco(self.a), self._banco(self.b)
        self.assertEqual(a, b)
        codigo, seleccion = self._post(self.a, "/seleccion", a, x=335, y=231)
        self.assertEqual(codigo, 200)
        for ruta in ("/seleccion", "/reiniciar", "/ciclo"):
            self.assertEqual(self._post(self.b, ruta, b, x=360, y=122)[0], 409)
        self.demo.seleccionar.assert_called_once_with(335, 231, confirmacion=None, gemelos=False)
        self.demo.reiniciar.assert_not_called()
        self.demo.ejecutar.assert_not_called()
        codigo, resultado = self._post(self.a, "/ciclo", seleccion["revision"])
        self.assertEqual((codigo, resultado["x"]), (200, 335))
        self.assertEqual(self._post(self.a, "/ciclo", seleccion["revision"])[0], 409)
        self.demo.ejecutar.assert_called_once()

    def test_dos_ciclos_conservan_su_grabacion(self) -> None:
        """Cada enlace reproduce su ciclo incluso tras otra selección."""
        ciclos = []
        for cliente, x in ((self.a, 335), (self.b, 360)):
            codigo, seleccion = self._post(cliente, "/seleccion", self._banco(cliente), x=x, y=231)
            self.assertEqual(codigo, 200)
            codigo, resultado = self._post(cliente, "/ciclo", seleccion["revision"])
            self.assertEqual(codigo, 200)
            ciclos.append((resultado["ciclo_id"], x))
        for ciclo, x in ciclos:
            self.a.request("GET", f"/ciclo.mp4?robot=so101&ciclo={ciclo}")
            respuesta = self.a.getresponse()
            self.assertEqual(respuesta.status, 200)
            self.assertEqual(respuesta.read(), f"grabación del clic {x}".encode())
