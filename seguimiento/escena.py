"""Escena MuJoCo: convierte un guion en imágenes y máscaras verdaderas.

Los objetos son cuerpos ``mocap``: se colocan en cada fotograma sin simular dinámica.
Grupos de geometrías: 0, mesa y objetivo; 1, objetos que pueden tapar al objetivo
(distractores, barra y decoración). El área del objetivo sin oclusión se obtiene
repitiendo el renderizado de segmentación con el grupo 1 oculto.

La semilla determina el aspecto; la condición, junto con la semilla, el movimiento. Tres
condiciones cambian además la imagen: ``pequeno`` reduce el objetivo, ``camuflaje`` le
da una textura parecida a la de la mesa y ``degradada`` añade desenfoque por movimiento
(media de varios instantes) y ruido. En ella la verdad es la máscara del instante central.
"""

import colorsys
from collections.abc import Iterator
from dataclasses import dataclass

import mujoco
import numpy as np

from . import guion

FORMAS = ("taza", "bloque", "bote")
DECORACION = 6  # objetos de colores variados repartidos lejos del centro
TEXTURA = 512  # lado, en píxeles, de la textura de la mesa
MESA = 2.1  # semilado de la mesa, m; el borde no entra en el encuadre ni al apartar la vista
BALDOSA = 0.9  # m que cubre cada repetición de la textura, por semilado
BARRA = (0.042, 0.012, 0.13)  # semiejes de la barra oclusora, m; tapa el objeto más ancho
PANTALLA = (0.22, 0.012, 0.16)  # semiejes de la pantalla de la condición ``oculto``, m
CARA = 256  # lado, en píxeles, de cada cara de la textura de camuflaje
APARCADO = (0.0, 0.0, -2.0)  # posición de los cuerpos retirados, bajo la mesa
# Entero nativo: comparar un vector de NumPy con la enumeración de MuJoCo es unas 100 veces más lento.
TIPO_GEOM = int(mujoco.mjtObj.mjOBJ_GEOM)


@dataclass(frozen=True)
class Fotograma:
    """Una imagen con su verdad de referencia."""

    imagen: np.ndarray  # RGB uint8 (alto, ancho, 3)
    mascara: np.ndarray  # píxeles visibles del objetivo (bool)
    fraccion_visible: float  # área visible / área sin oclusores, en [0, 1]


@dataclass(frozen=True)
class Aspecto:
    """Rasgos del objetivo que cambian con la semilla."""

    forma: str
    color: tuple[float, float, float]


def sortear_aspecto(semilla: int) -> Aspecto:
    """Elige forma y color del objetivo; la misma semilla da el mismo resultado."""
    rng = np.random.default_rng([semilla, 1])
    forma = FORMAS[int(rng.integers(len(FORMAS)))]
    color = colorsys.hsv_to_rgb(float(rng.uniform()), float(rng.uniform(0.7, 0.9)), float(rng.uniform(0.65, 0.85)))
    return Aspecto(forma, color)


# Piezas de cada forma: (tipo, semiejes, posición, es_banda), en metros y a escala 1.
PIEZAS = {
    "taza": (
        ("cylinder", (0.035, 0.04), (0, 0, 0.04), False),
        ("box", (0.012, 0.006, 0.022), (0.045, 0, 0.042), False),
        ("cylinder", (0.0355, 0.006), (0, 0, 0.055), True),
    ),
    "bloque": (
        ("box", (0.045, 0.03, 0.028), (0, 0, 0.028), False),
        ("box", (0.012, 0.0305, 0.0285), (0.02, 0, 0.028), True),
    ),
    "bote": (
        ("cylinder", (0.028, 0.052), (0, 0, 0.052), False),
        ("cylinder", (0.012, 0.012), (0, 0, 0.115), True),
    ),
}


def _geometrias(
    forma: str, color: tuple[float, float, float], grupo: int, escala: float = 1.0, material: str | None = None
) -> str:
    """Geometrías MJCF de un objeto, apoyado sobre z = 0 del cuerpo que lo contiene.

    Args:
        forma: clave de :data:`PIEZAS`.
        color: RGB en [0, 1]; se ignora si hay material.
        grupo: grupo de geometría.
        escala: factor sobre todas las medidas.
        material: material que sustituye a los colores, banda incluida.
    """
    geoms = []
    for tipo, semiejes, posicion, es_banda in PIEZAS[forma]:
        tono = (0.92, 0.92, 0.88) if es_banda else color
        acabado = f'material="{material}"' if material else f'rgba="{tono[0]:.4f} {tono[1]:.4f} {tono[2]:.4f} 1"'
        medidas = " ".join(f"{v * escala:.5f}" for v in semiejes)
        lugar = " ".join(f"{v * escala:.5f}" for v in posicion)
        geoms.append(
            f'<geom type="{tipo}" size="{medidas}" pos="{lugar}" {acabado} group="{grupo}" '
            'contype="0" conaffinity="0"/>'
        )
    return "".join(geoms)


def _xml(semilla: int, ancho: int, alto: int, escala: float, camuflado: bool) -> str:
    """Compone la descripción MJCF de la escena de una semilla."""
    aspecto = sortear_aspecto(semilla)
    objetivo = _geometrias(aspecto.forma, aspecto.color, 0, escala, "camuflaje" if camuflado else None)
    gemelo = _geometrias(aspecto.forma, aspecto.color, 1)
    rng = np.random.default_rng([semilla, 3])
    decoracion = []
    for i in range(DECORACION):
        # Sectores repartidos en un anillo: ninguno nace encima del objetivo.
        angulo = 2 * np.pi * (i + rng.uniform(0.15, 0.85)) / DECORACION
        radio = rng.uniform(0.27, 0.42)
        color = colorsys.hsv_to_rgb(float(rng.uniform()), float(rng.uniform(0.2, 0.8)), float(rng.uniform(0.4, 0.8)))
        decoracion.append(
            f'<body pos="{radio * np.cos(angulo):.4f} {radio * np.sin(angulo):.4f} 0" '
            f'euler="0 0 {rng.uniform(0, 360):.1f}">'
            f"{_geometrias(FORMAS[int(rng.integers(len(FORMAS)))], color, 1)}</body>"
        )
    return f"""
<mujoco model="seguimiento">
  <visual>
    <global offwidth="{ancho}" offheight="{alto}" fovy="45"/>
    <headlight ambient="0.35 0.35 0.35" diffuse="0.2 0.2 0.2" specular="0 0 0"/>
  </visual>
  <asset>
    <texture name="mesa" type="2d" builtin="flat" width="{TEXTURA}" height="{TEXTURA}" rgb1="0.5 0.45 0.38"/>
    <material name="mesa" texture="mesa" texrepeat="{MESA / BALDOSA:.4f} {MESA / BALDOSA:.4f}" specular="0.05"/>
    <texture name="camuflaje" type="cube" builtin="flat" width="{CARA}" height="{CARA}" rgb1="0.5 0.45 0.38"/>
    <material name="camuflaje" texture="camuflaje" specular="0.05"/>
  </asset>
  <worldbody>
    <light pos="0.3 -0.4 1.4" dir="-0.2 0.25 -1" diffuse="0.6 0.6 0.6" specular="0.1 0.1 0.1"/>
    <geom name="mesa" type="box" size="{MESA} {MESA} 0.01" pos="0 0 -0.01" material="mesa" group="0"/>
    <body name="objetivo" mocap="true">{objetivo}</body>
    <body name="distractor0" mocap="true">{gemelo}</body>
    <body name="distractor1" mocap="true">{gemelo}</body>
    <body name="pantalla" mocap="true">
      <geom type="box" size="{PANTALLA[0]} {PANTALLA[1]} {PANTALLA[2]}" rgba="0.18 0.19 0.2 1" group="1"
            contype="0" conaffinity="0"/>
    </body>
    <body name="barra" mocap="true">
      <geom type="box" size="{BARRA[0]} {BARRA[1]} {BARRA[2]}" rgba="0.18 0.19 0.2 1" group="1"
            contype="0" conaffinity="0"/>
    </body>
    {"".join(decoracion)}
  </worldbody>
</mujoco>"""


def _textura(semilla: int) -> np.ndarray:
    """Mesa moteada: ruido a dos escalas, que da puntos de apoyo al flujo óptico."""
    rng = np.random.default_rng([semilla, 4])
    grueso = np.kron(rng.normal(0, 1, (32, 32)), np.ones((TEXTURA // 32, TEXTURA // 32)))
    fino = np.kron(rng.normal(0, 1, (256, 256)), np.ones((TEXTURA // 256, TEXTURA // 256)))
    tono = np.array([128.0, 114.0, 96.0])
    return np.clip(tono + (14 * grueso + 11 * fino)[..., None], 0, 255).astype(np.uint8)


def _textura_camuflaje(semilla: int) -> np.ndarray:
    """Seis caras con el mismo tono y moteado que la mesa, con manchas de tamaño parecido."""
    rng = np.random.default_rng([semilla, 6])
    forma = (6 * CARA, CARA)
    grueso = np.kron(rng.normal(0, 1, (forma[0] // 64, forma[1] // 64)), np.ones((64, 64)))
    fino = np.kron(rng.normal(0, 1, (forma[0] // 16, forma[1] // 16)), np.ones((16, 16)))
    tono = np.array([128.0, 114.0, 96.0])
    return np.clip(tono + (14 * grueso + 11 * fino)[..., None], 0, 255).astype(np.uint8)


def degradar(imagenes: list[np.ndarray], sigma: float, semilla: int, indice: int) -> np.ndarray:
    """Media de los instantes de la exposición más ruido gaussiano reproducible.

    Args:
        imagenes: instantes RGB uint8 de una misma exposición.
        sigma: desviación del ruido en niveles de gris.
        semilla: identifica la secuencia.
        indice: número de fotograma; cada uno tiene su propio ruido.
    """
    media = np.mean(np.stack(imagenes), axis=0)
    ruido = np.random.default_rng([semilla, 5, indice]).normal(0.0, sigma, media.shape)
    return np.clip(np.rint(media + ruido), 0, 255).astype(np.uint8)


class Escena:
    """Renderizador de una semilla. Usar con ``with`` para liberar el contexto gráfico."""

    def __init__(self, semilla: int, ancho: int, alto: int, escala: float = 1.0, camuflado: bool = False) -> None:
        """Compila el modelo y abre los renderizadores.

        Args:
            semilla: determina aspecto del objetivo, decoración y textura.
            ancho: anchura de imagen en píxeles.
            alto: altura de imagen en píxeles.
            escala: factor sobre el tamaño del objetivo.
            camuflado: sustituye los colores del objetivo por la textura de camuflaje.
        """
        self.semilla = semilla
        self.modelo = mujoco.MjModel.from_xml_string(_xml(semilla, ancho, alto, escala, camuflado))
        for nombre, textura in (("mesa", _textura(semilla)), ("camuflaje", _textura_camuflaje(semilla))):
            inicio = self.modelo.tex_adr[self.modelo.texture(nombre).id]
            self.modelo.tex_data[inicio : inicio + textura.size] = textura.ravel()
        self.datos = mujoco.MjData(self.modelo)

        cuerpo = self.modelo.body("objetivo").id
        self._geoms_objetivo = np.flatnonzero(self.modelo.geom_bodyid == cuerpo)
        self._mocap = {
            nombre: self.modelo.body(nombre).mocapid[0]
            for nombre in ("objetivo", "distractor0", "distractor1", "barra", "pantalla")
        }
        self._con_todo = mujoco.MjvOption()
        self._sin_oclusores = mujoco.MjvOption()
        self._sin_oclusores.geomgroup[1] = 0
        self._luz_base = self.modelo.light_diffuse.copy()
        self._frontal_base = (
            self.modelo.vis.headlight.ambient.copy(),
            self.modelo.vis.headlight.diffuse.copy(),
        )
        self._color = mujoco.Renderer(self.modelo, alto, ancho)
        # La segmentación exige renderizar sin antialias: al promediar muestras en los bordes se
        # mezclan identificadores y aparecen píxeles del objetivo sobre otros objetos. El número
        # de muestras se lee al crear el contexto, así que solo afecta a este renderizador.
        muestras = self.modelo.vis.quality.offsamples
        self.modelo.vis.quality.offsamples = 0
        self._segmentacion = mujoco.Renderer(self.modelo, alto, ancho)
        self._segmentacion.enable_segmentation_rendering()
        self.modelo.vis.quality.offsamples = muestras

    def __enter__(self) -> "Escena":
        """Devuelve la propia escena."""
        return self

    def __exit__(self, *_: object) -> None:
        """Libera los renderizadores."""
        self.cerrar()

    def cerrar(self) -> None:
        """Libera los contextos gráficos."""
        self._color.close()
        self._segmentacion.close()

    def _colocar(self, instante: guion.Instante) -> mujoco.MjvCamera:
        """Aplica un instante al modelo y devuelve la cámara correspondiente."""
        posiciones = self.datos.mocap_pos
        posiciones[self._mocap["objetivo"]] = (*instante.objetivo, 0.0)
        gemelos = () if instante.distractores is None else instante.distractores
        for i in range(2):
            posiciones[self._mocap[f"distractor{i}"]] = (*gemelos[i], 0.0) if i < len(gemelos) else APARCADO
        posiciones[self._mocap["pantalla"]] = APARCADO if instante.pantalla is None else instante.pantalla
        posiciones[self._mocap["barra"]] = APARCADO if instante.barra is None else instante.barra
        self.modelo.light_diffuse[:] = self._luz_base * instante.luz
        self.modelo.vis.headlight.ambient[:] = self._frontal_base[0] * instante.luz
        self.modelo.vis.headlight.diffuse[:] = self._frontal_base[1] * instante.luz
        mujoco.mj_forward(self.modelo, self.datos)

        direccion = instante.mira - instante.camara
        distancia = float(np.linalg.norm(direccion))
        camara = mujoco.MjvCamera()
        camara.type = mujoco.mjtCamera.mjCAMERA_FREE
        camara.lookat[:] = instante.mira
        camara.distance = distancia
        camara.azimuth = float(np.degrees(np.arctan2(direccion[1], direccion[0])))
        camara.elevation = float(np.degrees(np.arcsin(direccion[2] / distancia)))
        return camara

    def _mascara(self, camara: mujoco.MjvCamera, opciones: mujoco.MjvOption) -> np.ndarray:
        """Píxeles cuyo geom visible pertenece al objetivo."""
        self._segmentacion.update_scene(self.datos, camera=camara, scene_option=opciones)
        salida = self._segmentacion.render()  # canales: identificador y tipo de objeto
        es_geom = salida[..., 1] == TIPO_GEOM
        return es_geom & np.isin(salida[..., 0], self._geoms_objetivo)

    def imagen(self, instante: guion.Instante) -> np.ndarray:
        """Solo la imagen en color de un instante."""
        camara = self._colocar(instante)
        self._color.update_scene(self.datos, camera=camara, scene_option=self._con_todo)
        return self._color.render().copy()

    def renderizar(self, instante: guion.Instante) -> Fotograma:
        """Produce la imagen, la máscara visible y la fracción visible de un instante."""
        camara = self._colocar(instante)
        self._color.update_scene(self.datos, camera=camara, scene_option=self._con_todo)
        imagen = self._color.render().copy()
        mascara = self._mascara(camara, self._con_todo)
        completa = int(self._mascara(camara, self._sin_oclusores).sum())
        fraccion = min(1.0, int(mascara.sum()) / completa) if completa else 0.0
        return Fotograma(imagen, mascara, fraccion)


def secuencia(semilla: int, condicion: str, config: dict, fotogramas: int | None = None) -> Iterator[Fotograma]:
    """Genera en orden los fotogramas de una secuencia.

    Args:
        semilla: identifica la secuencia.
        condicion: una de :data:`seguimiento.guion.CONDICIONES`.
        config: configuración cargada.
        fotogramas: sustituye la longitud configurada (para pruebas).
    """
    total = fotogramas or config["secuencia"]["fotogramas"]
    fps = config["secuencia"]["fps"]
    dificultad = config["dificultad"]
    instantes = guion.generar(semilla, condicion, total, fps, dificultad)
    exposicion: list[list[guion.Instante]] = []
    if condicion == "degradada":
        desfases = np.linspace(-0.5, 0.5, dificultad["submuestras"]) * dificultad["exposicion"]
        exposicion = [guion.generar(semilla, condicion, total, fps, dificultad, float(d)) for d in desfases]
    escala = dificultad["escala_pequeno"] if condicion == "pequeno" else 1.0
    ancho, alto = config["imagen"]["ancho"], config["imagen"]["alto"]
    with Escena(semilla, ancho, alto, escala, camuflado=condicion == "camuflaje") as escena:
        for i, instante in enumerate(instantes):
            fotograma = escena.renderizar(instante)
            if exposicion:
                muestras = [escena.imagen(serie[i]) for serie in exposicion]
                imagen = degradar(muestras, dificultad["ruido_sigma"], semilla, i)
                fotograma = Fotograma(imagen, fotograma.mascara, fotograma.fraccion_visible)
            yield fotograma
