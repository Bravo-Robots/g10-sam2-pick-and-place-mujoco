"""Pruebas del congelado y de la reanudación. No generan ninguna secuencia confirmatoria."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from seguimiento import estudio


def _repositorio(raiz: Path) -> None:
    """Crea ficheros ficticios en las rutas congeladas."""
    for nombre in estudio.CONGELADOS:
        (raiz / nombre).parent.mkdir(parents=True, exist_ok=True)
        (raiz / nombre).write_bytes(f"{nombre}\n".encode())


class CongeladoPruebas(unittest.TestCase):
    """El estudio solo corre sobre lo que se congeló."""

    def setUp(self) -> None:
        """Repositorio temporal."""
        self.carpeta = tempfile.TemporaryDirectory()
        self.raiz = Path(self.carpeta.name)
        _repositorio(self.raiz)

    def tearDown(self) -> None:
        """Borra el temporal."""
        self.carpeta.cleanup()

    def test_sin_congelar_no_se_ejecuta(self) -> None:
        """Falta el fichero de huellas."""
        with self.assertRaises(estudio.ProtocoloError):
            estudio.verificar(self.raiz)

    def test_detecta_cambios_y_no_sobrescribe(self) -> None:
        """Cambiar un fichero invalida el congelado; el salto de línea no cuenta."""
        estudio.congelar(self.raiz)
        huella = estudio.verificar(self.raiz)
        objetivo = self.raiz / "config" / "estudio.toml"
        objetivo.write_bytes(b"config/estudio.toml\r\n")
        self.assertEqual(estudio.verificar(self.raiz), huella)
        objetivo.write_bytes(b"otra cosa\n")
        with self.assertRaisesRegex(estudio.ProtocoloError, "estudio.toml"):
            estudio.verificar(self.raiz)
        with self.assertRaises(estudio.ProtocoloError):
            estudio.congelar(self.raiz)

    def test_todo_lo_congelado_existe(self) -> None:
        """La lista corresponde a ficheros reales del repositorio."""
        real = Path(__file__).resolve().parent.parent
        self.assertEqual([n for n in estudio.CONGELADOS if not (real / n).is_file()], [])


class ReanudacionPruebas(unittest.TestCase):
    """Una interrupción no repite ni pierde secuencias."""

    TAREAS = [("estable", 1), ("estable", 2), ("luz", 1)]

    def test_reanuda_donde_estaba(self) -> None:
        """Tras un fallo y una línea a medias, solo se evalúa lo pendiente."""
        llamadas: list[tuple[str, int]] = []

        def evaluar(condicion: str, semilla: int, falla: bool = False) -> dict:
            if falla and condicion == "luz":
                raise RuntimeError("corte")
            llamadas.append((condicion, semilla))
            return {"valor": semilla}

        with tempfile.TemporaryDirectory() as carpeta, contextlib.redirect_stdout(io.StringIO()):
            parcial = Path(carpeta) / "parcial.jsonl"
            with self.assertRaises(RuntimeError):
                estudio.recorrer(parcial, "h", self.TAREAS, lambda c, s: evaluar(c, s, True), print)
            with parcial.open("a", encoding="utf-8") as fichero:
                fichero.write('{"condicion": "luz", "semi')  # escritura interrumpida
            registros = estudio.recorrer(parcial, "h", self.TAREAS, evaluar, print)
            self.assertEqual(llamadas, self.TAREAS)
            self.assertEqual([(r["condicion"], r["semilla"]) for r in registros], self.TAREAS)
            self.assertEqual(estudio.recorrer(parcial, "h", self.TAREAS, evaluar, print), registros)
            self.assertEqual(llamadas, self.TAREAS)
            with self.assertRaises(estudio.ProtocoloError):
                estudio.recorrer(parcial, "otra", self.TAREAS, evaluar, print)


if __name__ == "__main__":
    unittest.main()
