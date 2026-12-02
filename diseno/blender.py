"""Construye el archivo editable con ambas células y renderiza los conjuntos."""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector


def lineal(valor):
    return valor / 12.92 if valor <= 0.04045 else ((valor + 0.055) / 1.055) ** 2.4


def material(elemento, acabados):
    acabado = elemento["acabado"]
    nombre = acabado or elemento["nombre"]
    existente = bpy.data.materials.get(nombre)
    if existente:
        return existente
    mat = bpy.data.materials.new(nombre)
    mat.diffuse_color = (*elemento["color"], 1)
    mat.use_nodes = True
    nodos = mat.node_tree.nodes
    conectar = mat.node_tree.links.new
    shader = nodos.get("Principled BSDF")
    rgb = elemento["color"]
    metal, rugosidad = 0.10, 0.45
    if acabado.startswith("g10_"):
        rgb, metal, rugosidad = acabados[acabado.removeprefix("g10_")]
    elif acabado in {"pale_silver", "metal_silver"}:
        metal, rugosidad = 0.82, 0.31
    elif acabado == "matte_black":
        metal, rugosidad = 0.30, 0.45
    elif elemento["nombre"] == "fondo":
        metal, rugosidad = 0, 0.66
        rgb = (0.21, 0.24, 0.28)
    shader.inputs["Base Color"].default_value = (*map(lineal, rgb), 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rugosidad
    if acabado == "g10_vidrio":
        shader.inputs["Coat Weight"].default_value = 0.65
    if acabado == "g10_indicador":
        shader.inputs["Emission Color"].default_value = (*map(lineal, rgb), 1)
        shader.inputs["Emission Strength"].default_value = 1.2
    if elemento["nombre"] == "difusor":
        shader.inputs["Emission Color"].default_value = (0.78, 0.87, 1, 1)
        shader.inputs["Emission Strength"].default_value = 1.0

    if acabado in {"g10_aluminio", "g10_placa", "g10_goma", "matte_black", "pale_silver"} or "_so101_" in acabado:
        ruido = nodos.new("ShaderNodeTexNoise")
        ruido.inputs["Scale"].default_value = 1900 if metal > 0.5 else 1100
        ruido.inputs["Detail"].default_value = 1.4
        coordenadas = nodos.new("ShaderNodeTexCoord")
        conectar(coordenadas.outputs["Object"], ruido.inputs["Vector"])
        relieve = nodos.new("ShaderNodeBump")
        relieve.inputs["Strength"].default_value = 0.22
        relieve.inputs["Distance"].default_value = 0.00015
        conectar(ruido.outputs["Fac"], relieve.inputs["Height"])
        conectar(relieve.outputs["Normal"], shader.inputs["Normal"])
    return mat


def mover_a(objeto, coleccion):
    for actual in list(objeto.users_collection):
        actual.objects.unlink(objeto)
    coleccion.objects.link(objeto)


def geometria(elemento, mallas, coleccion, acabados):
    nombre = elemento["nombre"]
    tipo = elemento["tipo"]
    medidas = elemento["medida"]
    if tipo == "mesh":
        id_malla = elemento["malla"]
        nombre_malla = "Referencia " + id_malla
        datos = bpy.data.meshes.get(nombre_malla)
        if datos is None:
            datos = bpy.data.meshes.new(nombre_malla)
            datos.from_pydata(mallas[f"v_{id_malla}"].tolist(), [], mallas[f"f_{id_malla}"].tolist())
            datos.update()
            for cara in datos.polygons:
                cara.use_smooth = True
        objeto = bpy.data.objects.new(nombre, datos)
        coleccion.objects.link(objeto)
        aristas = objeto.modifiers.new("Aristas de la malla de referencia", "EDGE_SPLIT")
        aristas.split_angle = math.radians(39)
    else:
        if tipo == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=medidas[0], depth=2 * medidas[1])
        elif tipo == "plane":
            bpy.ops.mesh.primitive_plane_add(size=200)
        else:
            bpy.ops.mesh.primitive_cube_add(size=2)
            bpy.context.object.scale = medidas
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        objeto = bpy.context.object
        objeto.name = nombre
        mover_a(objeto, coleccion)
        if min(medidas) >= 0.001 and tipo != "plane":
            bisel = objeto.modifiers.new("Aristas mecanizadas", "BEVEL")
            bisel.width = min(0.0012, min(medidas) * 0.28)
            bisel.segments = 3
            bisel.limit_method = "ANGLE"
            objeto.modifiers.new("Normales ponderadas", "WEIGHTED_NORMAL")
    objeto.location = elemento["centro"]
    objeto.rotation_mode = "QUATERNION"
    objeto.rotation_quaternion = Matrix(elemento["matriz"]).to_quaternion()
    if not objeto.data.materials:
        objeto.data.materials.append(material(elemento, acabados))


def apuntar(objeto, objetivo):
    direccion = Vector(objetivo) - objeto.location
    objeto.rotation_euler = direccion.to_track_quat("-Z", "Y").to_euler()


def luz(nombre, pos, mira, potencia, ancho, tono, coleccion):
    datos = bpy.data.lights.new(nombre, "AREA")
    datos.energy = potencia
    datos.color = tono
    datos.shape = "DISK"
    datos.size = ancho
    objeto = bpy.data.objects.new(nombre, datos)
    coleccion.objects.link(objeto)
    objeto.location = pos
    apuntar(objeto, mira)


def construir(clave, origen, destino, escena):
    datos = json.loads((origen / clave / "geometria.json").read_text())
    mallas = np.load(origen / clave / "mallas.npz")
    escena.name = datos["robot"]
    bpy.context.window.scene = escena
    escena.unit_settings.system = "METRIC"
    escena.unit_settings.length_unit = "METERS"
    escena.world = bpy.data.worlds.new("Iluminación ambiente")
    escena.world.use_nodes = True
    escena.world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.22, 0.30, 1)
    escena.world.node_tree.nodes["Background"].inputs[1].default_value = 0.33

    capas = {}
    nombres = {
        "equipo": "Bancada y visión",
        "robot": datos["robot"],
        "piezas": "Piezas de prueba",
        "luz": "Cámaras y luz",
    }
    for id_capa, titulo in nombres.items():
        coleccion = bpy.data.collections.new(titulo)
        escena.collection.children.link(coleccion)
        capas[id_capa] = coleccion
    for elemento in datos["elementos"]:
        geometria(elemento, mallas, capas[elemento["grupo"]], datos["materiales"])

    luces = capas["luz"]
    luz("Principal difusa", (0.45, -0.50, 0.92), (0.03, 0, 0.14), 57, 0.61, (1, 0.91, 0.82), luces)
    luz("Relleno", (-0.58, -0.12, 0.65), (0, 0, 0.18), 34, 0.65, (0.77, 0.87, 1), luces)
    luz("Contraluz", (0.11, 0.65, 0.70), (0, 0, 0.22), 68, 0.43, (0.83, 0.91, 1), luces)
    luz("Iluminador de bancada", (0.117, 0.064, 0.431), (0.11, 0.06, 0), 2.5, 0.105, (0.93, 0.97, 1), luces)

    objetivo = bpy.data.cameras.new("Óptica de selección")
    objetivo.sensor_fit = "VERTICAL"
    objetivo.sensor_height = 32
    objetivo.lens = 16 / math.tan(math.radians(datos["fovy"]) / 2)
    objetivo.clip_start = 0.001
    sensor = bpy.data.objects.new("Cámara cenital calibrada", objetivo)
    luces.objects.link(sensor)
    sensor.location = datos["cenital"]
    sensor["resolucion_vision"] = "640 × 480"

    optica = bpy.data.cameras.new("Vista de conjunto")
    optica.lens = 38
    camara = bpy.data.objects.new("Vista de conjunto", optica)
    luces.objects.link(camara)
    camara.location = (0.56, -0.80, 0.54) if clave == "so101" else (0.56, -0.92, 0.57)
    apuntar(camara, (0.015, 0.009, 0.168) if clave == "so101" else (-0.032, 0.017, 0.178))
    escena.camera = camara
    escena.render.engine = "CYCLES"
    escena.render.threads_mode = "FIXED"
    escena.render.threads = 8
    escena.cycles.samples = 32
    escena.cycles.use_denoising = True
    escena.render.resolution_x = 1440
    escena.render.resolution_y = 1080
    escena.render.resolution_percentage = 100
    escena.view_settings.view_transform = "AgX"
    escena.view_settings.exposure = -0.25
    escena.render.image_settings.file_format = "PNG"
    escena.render.filepath = str(destino / f"G10_{clave}_render.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    indice = sys.argv.index("--") + 1
    origen, destino = [Path(argumento).resolve() for argumento in sys.argv[indice : indice + 2]]
    destino.mkdir(parents=True, exist_ok=True)
    so101 = bpy.context.scene
    construir("so101", origen, destino, so101)
    construir("openarm", origen, destino, bpy.data.scenes.new("OpenArm v2"))
    bpy.context.window.scene = so101
    for pantalla in bpy.data.screens:
        for area in pantalla.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    for escena in bpy.data.scenes:
        escena.render.filepath = "//renders/" + Path(escena.render.filepath).name
    bpy.ops.wm.save_as_mainfile(filepath=str(destino / "G10_Celulas.blend"))
