"""Exporta la geometría y una pose de agarre de cada celda para CAD y Blender."""

import argparse
import json
from pathlib import Path

import mujoco as mj
import numpy as np

from seguimiento.bancada import CAMARA_FOVY, MATERIALES
from seguimiento.manipulacion import MODELOS, PIEZAS, Celda

TIPOS = {
    mj.mjtGeom.mjGEOM_PLANE: "plane",
    mj.mjtGeom.mjGEOM_BOX: "box",
    mj.mjtGeom.mjGEOM_CYLINDER: "cylinder",
    mj.mjtGeom.mjGEOM_MESH: "mesh",
}


def exportar(clave: str, salida: Path) -> None:
    """Guarda mallas locales, transformaciones de escena y acabados en metros."""
    celda = Celda(MODELOS[clave], clave)
    try:
        # La pose proviene del ciclo real de MuJoCo con el cubo naranja entre los dedos.
        for muestra in celda.ciclo(np.array(PIEZAS["naranja"])):
            if muestra.fase == "Traslado":
                break
        assert "naranja" in muestra.contacto_doble
        modelo, estado = celda.modelo, celda.datos
        elementos = []
        mallas = {}
        for i in range(modelo.ngeom):
            geo = modelo.geom(i)
            if int(geo.group[0]) == 3:
                continue
            tipo = TIPOS[mj.mjtGeom(int(geo.type[0]))]
            cuerpo = modelo.body(int(geo.bodyid[0])).name
            material = int(geo.matid[0])
            rgba = modelo.mat_rgba[material] if material >= 0 else geo.rgba
            acabado = modelo.material(material).name if material >= 0 else ""
            nombre = geo.name or f"{cuerpo}_{i}"
            if tipo == "mesh":
                malla = modelo.mesh(int(geo.dataid[0]))
                id_malla = malla.name
                if id_malla not in mallas:
                    v, f = int(malla.vertadr[0]), int(malla.faceadr[0])
                    mallas[id_malla] = (
                        modelo.mesh_vert[v : v + int(malla.vertnum[0])].copy(),
                        modelo.mesh_face[f : f + int(malla.facenum[0])].copy(),
                    )
            else:
                id_malla = None
            elementos.append(
                {
                    "nombre": nombre,
                    "grupo": "equipo" if cuerpo == "world" else ("piezas" if cuerpo in PIEZAS else "robot"),
                    "tipo": tipo,
                    "medida": geo.size.tolist(),
                    "centro": estado.geom_xpos[i].tolist(),
                    "matriz": estado.geom_xmat[i].reshape(3, 3).tolist(),
                    "color": rgba[:3].tolist(),
                    "acabado": acabado,
                    "malla": id_malla,
                }
            )
        cenital = estado.cam_xpos[modelo.camera("cenital").id].tolist()
        sala = {
            "robot": celda.robot.nombre,
            "cenital": cenital,
            "fovy": CAMARA_FOVY,
            "materiales": MATERIALES,
            "elementos": elementos,
        }
        destino = salida / clave
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "geometria.json").write_text(json.dumps(sala, indent=2) + "\n", encoding="utf-8")
        np.savez_compressed(
            destino / "mallas.npz",
            **{
                f"{prefijo}_{malla}": datos
                for malla, (vertices, caras) in mallas.items()
                for prefijo, datos in (("v", vertices), ("f", caras))
            },
        )
    finally:
        celda.cerrar()


def main() -> None:
    """Exporta ambos brazos en subcarpetas de la ruta elegida."""
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument("salida", type=Path)
    ruta = opciones.parse_args().salida
    for clave in MODELOS:
        exportar(clave, ruta)


if __name__ == "__main__":
    main()
