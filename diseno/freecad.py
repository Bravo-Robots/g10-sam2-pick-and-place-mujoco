"""Genera FreeCAD y STEP de ambas células a partir de la exportación de MuJoCo."""

import json
import math
import sys
from pathlib import Path

import FreeCAD as App
import Mesh
import numpy as np
import Part

MM = 1000


def vector(componentes):
    return App.Vector(*(float(v) for v in componentes))


def solid(elemento, openarm):
    """Construye sólidos de utillaje en milímetros."""
    name = elemento["nombre"]
    sx, sy, sz = np.array(elemento["medida"]) * MM
    if elemento["tipo"] == "cylinder":
        forma = Part.makeCylinder(sx, 2 * sy, App.Vector(0, 0, -sy))
        if "tornillo" in name:
            vertices = [
                App.Vector(sx * 0.54 * math.cos(i * math.pi / 3), sx * 0.54 * math.sin(i * math.pi / 3), sy - 0.65)
                for i in range(6)
            ]
            hueco = Part.Face(Part.makePolygon(vertices + [vertices[0]])).extrude(App.Vector(0, 0, 1))
            forma = forma.cut(hueco)
        return forma
    forma = Part.makeBox(2 * sx, 2 * sy, 2 * sz, App.Vector(-sx, -sy, -sz))
    if name == "mesa":
        puntos = [(x, y) for x in (-222, 222) for y in (-164, 164)]
        puntos += [(217, 122), (217, 176)]
        if openarm:
            puntos.extend((x, y) for x in (-242, -138) for y in (-20, 90))
        for x, y in puntos:
            broca = Part.makeCylinder(2.6, 2 * sz + 2, App.Vector(x, y, -sz - 1))
            forma = forma.cut(broca)
    elif name == "brida_openarm":
        for x in (-52, 52):
            for y in (-55, 55):
                forma = forma.cut(Part.makeCylinder(2.6, 2 * sz + 2, App.Vector(x, y, -sz - 1)))
    elif name == "columna_gantry":
        for x in (-10, 10):
            forma = forma.cut(Part.makeBox(3.4, 3, 2 * sz, App.Vector(x - 1.7, -sy - 0.1, -sz)))
    elif name == "voladizo_gantry":
        for x in (-9, 9):
            forma = forma.cut(Part.makeBox(2.8, 2 * sy, 2.6, App.Vector(x - 1.4, -sy, sz - 2.5)))
    return forma


def placement(elemento):
    matriz = App.Matrix()
    for i, fila in enumerate(elemento["matriz"], start=1):
        for j, valor in enumerate(fila, start=1):
            setattr(matriz, f"A{i}{j}", valor)
    x, y, z = (v * MM for v in elemento["centro"])
    matriz.A14, matriz.A24, matriz.A34 = x, y, z
    return App.Placement(matriz)


def generar(origen: Path, destino: Path) -> None:
    escena = json.loads((origen / "geometria.json").read_text())
    mallas = np.load(origen / "mallas.npz")
    clave = origen.name
    doc = App.newDocument(f"Celula_{clave}")
    doc.Label = f"G10 · {escena['robot']} · mm"
    grupos = {}
    for clave_grupo, titulo in {
        "equipo": "Bancada y visión",
        "robot": "Brazo · mallas de referencia",
        "piezas": "Piezas de prueba",
    }.items():
        grupo = doc.addObject("App::DocumentObjectGroup", clave_grupo)
        grupo.Label = titulo
        grupos[clave_grupo] = grupo
    solidos = []
    for i, elemento in enumerate(escena["elementos"]):
        tipo = elemento["tipo"]
        if tipo == "plane" or elemento["nombre"].startswith("ranura_"):
            continue
        if tipo == "mesh":
            objeto = doc.addObject("Mesh::Feature", f"Malla{i:03d}")
            id_malla = elemento["malla"]
            puntos = mallas[f"v_{id_malla}"] * MM
            caras = mallas[f"f_{id_malla}"]
            objeto.Mesh = Mesh.Mesh(puntos[caras].tolist())
        else:
            objeto = doc.addObject("Part::Feature", f"Solido{i:03d}")
            objeto.Shape = solid(elemento, clave == "openarm")
            if elemento["grupo"] != "robot" and elemento["nombre"] not in {"tapete", "marca_B"}:
                solidos.append(objeto)
        objeto.Label = elemento["nombre"].replace("_", " ")
        objeto.Placement = placement(elemento)
        if objeto.ViewObject is not None:
            objeto.ViewObject.ShapeColor = tuple(elemento["color"])
        grupos[elemento["grupo"]].addObject(objeto)
    doc.recompute()
    assert all(not obj.Shape.isNull() and obj.Shape.isValid() for obj in solidos)
    doc.saveAs(str(destino / f"G10_{clave}.FCStd"))
    Part.export(solidos, str(destino / f"G10_{clave}_bancada.step"))
    assert not Part.read(str(destino / f"G10_{clave}_bancada.step")).isNull()
    App.closeDocument(doc.Name)
    print(f"{clave}: {len(solidos)} piezas sólidas exportadas y STEP comprobado.")


if __name__ == "__main__":
    exportados, destino = map(Path, sys.argv[1:3])
    destino.mkdir(parents=True, exist_ok=True)
    for robot in ("so101", "openarm"):
        generar(exportados / robot, destino)
