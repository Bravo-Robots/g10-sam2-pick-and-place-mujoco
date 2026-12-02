"""Demostración independiente de recogida y depósito con brazos simulados."""

import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import mujoco as mj
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from .bancada import CAMARA, CAMARA_FOVY, MATERIALES, TAMANO_MESA, componentes

ANCHO, ALTO = 640, 480
PASO = 0.002
TIEMPO_REVISION = 0.3
TIEMPO_REVISION_TARDIA = 0.5
MEDIA_PIEZA = 0.015
ALTURA_MESA = TAMANO_MESA[2]
DESTINO = np.array([0.122, -0.065])
PIEZAS = {"azul": (0.071, 0.01), "naranja": (0.088, 0.076)}
COLORES = {"azul": ".10 .39 .89 1", "naranja": ".86 .27 .05 1"}
PADS = ("pad_fijo", "pad_movil")
CONTACTO_PAD = {"contype": "2", "conaffinity": "1", "friction": "1.3 .01 .001", "condim": "4", "mass": ".002"}


def _vector(valores: np.ndarray | tuple[float, ...]) -> str:
    return " ".join(map(str, valores))


def _caja(
    padre: ET.Element,
    nombre: str,
    posicion: np.ndarray | tuple[float, ...],
    mitades: tuple[float, ...],
    color: str,
    **atributos: str,
) -> ET.Element:
    return ET.SubElement(
        padre, "geom", name=nombre, type="box", pos=_vector(posicion), size=_vector(mitades), rgba=color, **atributos
    )


def _so101(modelo: ET.Element) -> None:
    mundo = modelo.find("worldbody")
    mundo.find("body").set("pos", "-.145 .01 .018")
    for cuerpo in mundo.iter("body"):
        for geo in cuerpo.findall("geom[@class='collision']"):
            if cuerpo.get("name") in {"gripper", "moving_jaw_so101_v1"}:
                cuerpo.remove(geo)
            else:
                geo.set("contype", "2")
                geo.set("conaffinity", "1")

    fija = mundo.find(".//body[@name='gripper']")
    movil = mundo.find(".//body[@name='moving_jaw_so101_v1']")
    desplazamiento = np.fromstring(movil.get("pos"), sep=" ")
    rotacion = Rotation.from_quat(np.fromstring(movil.get("quat"), sep=" "), scalar_first=True).inv()
    mitades = (0.0025, 0.010, 0.009)
    _caja(fija, "pad_fijo", (-0.018, 0.0, -0.091), mitades, ".08 .09 .10 1", **CONTACTO_PAD)
    punto_movil = rotacion.apply(np.array([0.001, 0.0, -0.091]) - desplazamiento)
    _caja(movil, "pad_movil", punto_movil, mitades, ".08 .09 .10 1", **CONTACTO_PAD).set(
        "quat", _vector(rotacion.as_quat(scalar_first=True))
    )


def _openarm(modelo: ET.Element) -> None:
    mundo = modelo.find("worldbody")
    mundo.remove(mundo.find("body[@name='openarm_left_base_link']"))
    mundo.remove(mundo.find("site[@name='arm_origin']"))
    base = mundo.find("body[@name='openarm_right_base_link']")
    base.set("pos", "-0.19 0.035 0.40")
    # En la vista unimanual el soporte fija la base en su nueva posición.
    fijo = {"contype": "0", "conaffinity": "0"}
    _caja(mundo, "soporte", (-0.19, 0.035, 0.212), (0.044, 0.046, 0.188), ".18 .22 .26 1", **fijo)
    _caja(
        mundo,
        "brida_openarm",
        (-0.19, 0.035, 0.021),
        (0.060, 0.064, 0.003),
        ".22 .27 .29 1",
        material="g10_placa",
        **fijo,
    )
    for lado in (-1, 1):
        for frente in (-1, 1):
            ET.SubElement(
                mundo,
                "geom",
                name=f"tornillo_openarm_{lado}_{frente}",
                type="cylinder",
                pos=_vector((-0.19 + lado * 0.052, 0.035 + frente * 0.055, 0.025)),
                size=".0035 .0016",
                material="g10_inox",
                **fijo,
            )
    for cuerpo in base.iter("body"):
        cuerpo.set("gravcomp", "1")
        for geo in cuerpo.findall("geom[@class='collision']"):
            if cuerpo.get("name").endswith("_finger"):
                cuerpo.remove(geo)
            else:
                geo.set("contype", "2")
                geo.set("conaffinity", "1")
    for lado, pad, centro_y in zip(("inner", "outer"), PADS, (-0.008, 0.008), strict=True):
        dedo = base.find(f".//body[@name='openarm_right_ee_{lado}_finger']")
        _caja(dedo, pad, (0.0, centro_y, -0.085), (0.012, 0.004, 0.008), ".10 .12 .13 1", **CONTACTO_PAD)
    for grupo in ("actuator", "equality"):
        elemento = modelo.find(grupo)
        for entrada in list(elemento):
            if "left" in entrada.get("name", ""):
                elemento.remove(entrada)
    usados = {geom.get("mesh") for geom in base.iter("geom")}
    activos = modelo.find("asset")
    for malla in activos.findall("mesh"):
        if malla.get("name") not in usados:
            activos.remove(malla)


@dataclass(frozen=True)
class Robot:
    """Parámetros de montaje, pinza y planificación específicos de cada brazo."""

    nombre: str
    montar: Callable[[ET.Element], None]
    pinza: str
    centro: tuple[float, float, float]
    semilla_ik: tuple[float, ...]
    reposo: tuple[float, float, float]
    dedos: int
    abierto: float
    cerrado: float
    ajuste_recogida_x: float
    ajuste_apertura_x: float
    altura_recogida: float
    altura_deposito: float
    camara: tuple[float, float, float]
    enfoque: tuple[float, float, float]
    fovy: float
    apertura_recogida_rad: float | None = None


ROBOTS = {
    "so101": Robot(
        nombre="SO-101",
        montar=_so101,
        pinza="gripper",
        centro=(0.002, 0.0, -0.091),
        semilla_ik=(0.0, -0.4, 0.6, 1.1, 0.0),
        reposo=(0.04, -0.105, 0.13),
        dedos=1,
        abierto=0.65,
        cerrado=-0.12,
        ajuste_recogida_x=-0.001,
        ajuste_apertura_x=-0.003,
        altura_recogida=0.038,
        altura_deposito=0.037,
        camara=(0.65, -0.79, 0.60),
        enfoque=(0.012, 0.022, 0.185),
        fovy=34,
    ),
    "openarm": Robot(
        nombre="OpenArm v2",
        montar=_openarm,
        pinza="openarm_right_ee_base_link",
        centro=(-0.00143, 0.0, -0.153),
        semilla_ik=(0.6, 2.0, -1.0, 1.4, 1.0, 0.1, -0.5),
        reposo=(-0.07, -0.12, 0.18),
        dedos=2,
        abierto=-0.25,
        cerrado=0.0,
        ajuste_recogida_x=0.0,
        ajuste_apertura_x=0.0,
        altura_recogida=0.033,
        altura_deposito=0.034,
        camara=(0.79, -0.83, 0.64),
        enfoque=(-0.06, 0.025, 0.174),
        fovy=38,
        apertura_recogida_rad=-0.17,
    ),
}

MODELOS = {
    "so101": Path("modelos/so101/so101_new_calib.xml"),
    "openarm": Path("modelos/openarm/openarm_bimanual.xml"),
}


def _modelo(referencia: Path, robot: Robot, semilado: float) -> mj.MjModel:
    modelo = ET.parse(referencia).getroot()
    modelo.find("compiler").set("meshdir", str(referencia.resolve().parent / "assets"))
    robot.montar(modelo)
    ET.SubElement(modelo, "option", timestep=str(PASO), integrator="implicitfast", cone="elliptic", iterations="80")
    visual = ET.SubElement(modelo, "visual")
    ET.SubElement(visual, "global", offwidth=str(ANCHO), offheight=str(ALTO))
    ET.SubElement(visual, "headlight", ambient=".27 .27 .27", diffuse=".21 .21 .21", specular=".04 .04 .04")
    ET.SubElement(visual, "map", znear=".002")
    ET.SubElement(visual, "quality", shadowsize="1024", offsamples="2")
    mundo = modelo.find("worldbody")
    activos = modelo.find("asset")
    for nombre, (rgb, metal, rugosidad) in MATERIALES.items():
        ET.SubElement(
            activos,
            "material",
            name=f"g10_{nombre}",
            rgba=_vector((*rgb, 1.0)),
            specular=str(0.2 + 0.6 * metal),
            shininess=str(1.0 - rugosidad),
        )
    for parte in componentes():
        bancada = parte.nombre == "tablero"
        ET.SubElement(
            mundo,
            "geom",
            name="mesa" if bancada else parte.nombre,
            type=parte.forma,
            pos=_vector(parte.centro),
            size=_vector(parte.medida),
            material=f"g10_{parte.material}",
            contype="1" if bancada else "0",
            conaffinity="1" if bancada else "0",
        )
    ET.SubElement(
        mundo,
        "geom",
        name="fondo",
        type="plane",
        pos="0 0 -.112",
        size="3 3 .01",
        rgba=".13 .16 .19 1",
        contype="0",
        conaffinity="0",
    )

    _caja(
        mundo,
        "marca_B",
        (*DESTINO, ALTURA_MESA),
        (0.026, 0.026, 0.00015),
        ".18 .45 .35 1",
        material="g10_zona_b",
        contype="0",
        conaffinity="0",
    )
    for nombre, (x, y) in PIEZAS.items():
        cuerpo = ET.SubElement(mundo, "body", name=nombre, pos=_vector((x, y, ALTURA_MESA + semilado)))
        ET.SubElement(cuerpo, "freejoint")
        _caja(cuerpo, nombre, (0.0, 0.0, 0.0), (semilado,) * 3, COLORES[nombre], mass=".035", friction="1 .01 .001")

    ET.SubElement(mundo, "camera", name="cenital", pos=_vector(CAMARA), fovy=str(CAMARA_FOVY))
    hacia = np.subtract(robot.enfoque, robot.camara)
    derecha = np.cross(hacia, [0.0, 0.0, 1.0])
    arriba = np.cross(derecha, hacia)
    ET.SubElement(
        mundo,
        "camera",
        name="general",
        pos=_vector(robot.camara),
        xyaxes=_vector(np.r_[derecha, arriba]),
        fovy=str(robot.fovy),
    )
    ET.SubElement(
        mundo, "light", pos="0 -.3 .7", dir="0 .3 -1", directional="true", diffuse=".52 .53 .55", ambient=".13 .13 .13"
    )
    ET.SubElement(
        mundo, "light", pos=".2 .3 .6", dir="-.2 -.3 -1", directional="true", diffuse=".24 .27 .30", castshadow="false"
    )
    return mj.MjModel.from_xml_string(ET.tostring(modelo, encoding="unicode"))


@dataclass(frozen=True)
class Medicion:
    """Verdad de simulación para evaluar el resultado, separada del controlador."""

    fase: str
    tiempo: float
    posiciones: dict[str, tuple[float, ...]]
    contacto_doble: frozenset[str]
    apoyo: frozenset[str]
    contacto_pinza: frozenset[str]


class Celda:
    """Ejecuta trayectorias articulares sobre una bancada simulada."""

    def __init__(
        self, referencia: Path, robot: str = "so101", *, lado_mm: float = MEDIA_PIEZA * 2000, gemelos: bool = False
    ) -> None:
        """Compila el modelo y deja las piezas en reposo."""
        self.robot = ROBOTS[robot]
        self._num_juntas = len(self.robot.semilla_ik)
        self._semilado = lado_mm / 2000
        self.modelo = _modelo(referencia, self.robot, self._semilado)
        self._color_naranja = self.modelo.geom("naranja").rgba.copy()
        self.piezas_gemelas(gemelos)
        self.datos = mj.MjData(self.modelo)
        self._ik = mj.MjData(self.modelo)
        self._pinza = self.modelo.body(self.robot.pinza).id
        self._camara = self.modelo.camera("cenital").id
        self._render = mj.Renderer(self.modelo, ALTO, ANCHO)
        self.modelo.vis.quality.offsamples = 0
        self._segmentacion = mj.Renderer(self.modelo, ALTO, ANCHO)
        self._segmentacion.enable_segmentation_rendering()
        self.reiniciar()

    def piezas_gemelas(self, activo: bool) -> None:
        """Configura la variante simulada con dos cubos de aspecto igual."""
        self.modelo.geom("naranja").rgba[:] = self.modelo.geom("azul").rgba if activo else self._color_naranja

    def cerrar(self) -> None:
        """Libera el contexto gráfico de MuJoCo."""
        self._segmentacion.close()
        self._render.close()

    def reiniciar(self) -> None:
        """Restaura la escena y aparca el brazo."""
        mj.mj_resetData(self.modelo, self.datos)
        inicio = self._resolver(np.asarray(self.robot.reposo), np.asarray(self.robot.semilla_ik))
        self.datos.qpos[: self._num_juntas] = inicio
        self.datos.qpos[self._num_juntas : self._num_juntas + self.robot.dedos] = self.robot.abierto
        self.datos.ctrl[:] = np.r_[inicio, self.robot.abierto]
        mj.mj_forward(self.modelo, self.datos)

    def imagen(self, camara: str = "cenital") -> np.ndarray:
        """Renderiza una vista RGB del estado actual."""
        self._render.update_scene(self.datos, camera=camara)
        return self._render.render()

    def mascaras_referencia(self) -> dict[str, np.ndarray]:
        """Devuelve los píxeles visibles de cada pieza para medir el seguimiento."""
        self._segmentacion.update_scene(self.datos, camera="cenital")
        ids = self._segmentacion.render()
        geometrias = ids[..., 1] == int(mj.mjtObj.mjOBJ_GEOM)
        return {nombre: geometrias & (ids[..., 0] == self.modelo.geom(nombre).id) for nombre in PIEZAS}

    def pixel_a_banco(self, x: float, y: float) -> np.ndarray:
        """Intersecta el rayo de la cámara con la cara superior del cubo."""
        focal = ALTO / (2 * np.tan(np.deg2rad(self.modelo.cam_fovy[self._camara]) / 2))
        rayo = np.array([(x + 0.5 - ANCHO / 2) / focal, (ALTO / 2 - y - 0.5) / focal, -1.0])
        origen = self.datos.cam_xpos[self._camara]
        direccion = self.datos.cam_xmat[self._camara].reshape(3, 3) @ rayo
        z = ALTURA_MESA + 2 * self._semilado
        return (origen + direccion * ((z - origen[2]) / direccion[2]))[:2]

    def _resolver(self, objetivo: np.ndarray, inicio: np.ndarray) -> np.ndarray:
        def residuo(articulaciones: np.ndarray) -> np.ndarray:
            self._ik.qpos[: self._num_juntas] = articulaciones
            mj.mj_forward(self.modelo, self._ik)
            matriz = self._ik.xmat[self._pinza].reshape(3, 3)
            punto = self._ik.xpos[self._pinza] + matriz @ self.robot.centro
            return np.r_[100 * (punto - objetivo), 3 * (matriz[:, 2] - [0.0, 0.0, 1.0]), 2 * matriz[1, 0]]

        limites = self.modelo.jnt_range[: self._num_juntas] + [0.001, -0.001]
        ajuste = least_squares(residuo, inicio, bounds=limites.T, max_nfev=100)
        if np.linalg.norm(ajuste.fun[:3]) > 0.20:
            raise ValueError("La pose solicitada queda fuera del alcance del brazo.")
        return ajuste.x

    def _medir(self, fase: str) -> Medicion:
        pares = {
            frozenset((self.modelo.geom(c.geom1).name, self.modelo.geom(c.geom2).name)) for c in self.datos.contact
        }
        posiciones = {nombre: tuple(self.datos.body(nombre).xpos) for nombre in PIEZAS}
        doble = frozenset(nombre for nombre in PIEZAS if all({nombre, pad} in pares for pad in PADS))
        apoyo = frozenset(nombre for nombre in PIEZAS if {nombre, "mesa"} in pares)
        pinza = frozenset(nombre for nombre in PIEZAS if any({nombre, pad} in pares for pad in PADS))
        return Medicion(fase, float(self.datos.time), posiciones, doble, apoyo, pinza)

    def desplazar_pieza(self, nombre: str, dx_mm: float, dy_mm: float, *, giro_deg: float = 0) -> None:
        """Aplica una perturbación de pose de prueba y conserva la altura del cubo."""
        cuerpo = self.modelo.body(nombre)
        junta = int(cuerpo.jntadr[0])
        direccion = int(self.modelo.jnt_qposadr[junta])
        self.datos.qpos[direccion : direccion + 2] += np.array([dx_mm, dy_mm]) / 1000
        if giro_deg:
            tramo = slice(direccion + 3, direccion + 7)
            antes = Rotation.from_quat(self.datos.qpos[tramo], scalar_first=True)
            giro = Rotation.from_euler("z", giro_deg, degrees=True)
            self.datos.qpos[tramo] = (giro * antes).as_quat(scalar_first=True)
        dof = int(self.modelo.jnt_dofadr[junta])
        self.datos.qvel[dof : dof + 6] = 0
        mj.mj_forward(self.modelo, self.datos)

    def aparcar(self, cada: int) -> Iterator[Medicion]:
        """Retira el brazo con la pinza abierta sin restablecer las piezas."""
        articulaciones = self._resolver(np.asarray(self.robot.reposo), np.asarray(self.robot.semilla_ik))
        retiro = (
            "Retirada de visión",
            self.datos.ctrl.copy(),
            np.r_[articulaciones, self.robot.abierto],
            round(0.8 / PASO),
        )
        yield from self._tramo(retiro, cada)

    def ciclo(
        self,
        objetivo: np.ndarray,
        cada: int = 20,
        *,
        observar: Callable[[], np.ndarray | None] | None = None,
        apertura_recogida_rad: float | None = None,
        segunda_revision: bool = False,
        ajustar_altura: bool = False,
    ) -> Iterator[Medicion]:
        """Ejecuta el ciclo y permite actualizar XY durante la aproximación."""
        aproximacion_s = 1.1
        apertura = apertura_recogida_rad if observar is None else None
        ajuste_z = 2 * (self._semilado - MEDIA_PIEZA) if ajustar_altura else 0.0
        consignas = self._planificar(objetivo, aproximacion_s, apertura, ajuste_z)
        desde = 0
        inicio_tramo = 0.0
        if observar is not None:
            revisiones = (TIEMPO_REVISION, TIEMPO_REVISION_TARDIA) if segunda_revision else (TIEMPO_REVISION,)
            for revision in revisiones:
                hasta = round((revision - inicio_tramo) / PASO)
                yield from self._tramo(consignas[0], cada, desde=desde, hasta=hasta)
                desde = hasta
                nuevo = observar()
                if nuevo is not None or apertura != apertura_recogida_rad:
                    objetivo = objetivo if nuevo is None else nuevo
                    apertura = apertura_recogida_rad
                    consignas = self._planificar(objetivo, aproximacion_s - revision, apertura, ajuste_z)
                    desde = 0
                    inicio_tramo = revision
        yield from self._tramo(consignas[0], cada, desde=desde)
        for consigna in consignas[1:]:
            yield from self._tramo(consigna, cada)

    def _planificar(
        self, objetivo: np.ndarray, aproximacion_s: float, apertura_recogida_rad: float | None, ajuste_z: float
    ) -> list[tuple[str, np.ndarray, np.ndarray, int]]:
        robot = self.robot
        x, y = objetivo + [robot.ajuste_recogida_x, 0.0]
        bx, by = DESTINO
        apertura_x = bx + robot.ajuste_apertura_x
        abierto, cerrado = robot.abierto, robot.cerrado
        recogida = abierto if apertura_recogida_rad is None else apertura_recogida_rad
        z_recogida = robot.altura_recogida + ajuste_z
        z_deposito = robot.altura_deposito + ajuste_z
        fases = (
            ("Aproximación", (x, y, 0.105), recogida, aproximacion_s),
            ("Descenso", (x, y, z_recogida), recogida, 1.3),
            ("Agarre", (x, y, z_recogida), cerrado, 0.8),
            ("Elevación", (x, y, 0.113), cerrado, 1.0),
            ("Traslado", (bx, by, 0.113), cerrado, 1.6),
            ("Depósito", (bx, by, z_deposito), cerrado, 1.1),
            ("Apertura", (apertura_x, by, z_deposito), abierto, 0.8),
            ("Retirada", (apertura_x, by, 0.115), abierto, 1.0),
            ("Aparcamiento", robot.reposo, abierto, 1.4),
            ("Estabilización", robot.reposo, abierto, 1.0),
        )
        anterior = self.datos.ctrl.copy()
        consignas = []
        for fase, posicion, pinza, segundos in fases:
            siguiente = np.r_[self._resolver(np.array(posicion), anterior[: self._num_juntas]), pinza]
            consignas.append((fase, anterior, siguiente, round(segundos / PASO)))
            anterior = siguiente
        return consignas

    def _tramo(
        self,
        consigna: tuple[str, np.ndarray, np.ndarray, int],
        cada: int,
        desde: int = 0,
        hasta: int | None = None,
    ) -> Iterator[Medicion]:
        fase, anterior, siguiente, pasos = consigna
        for paso in range(desde + 1, (pasos if hasta is None else hasta) + 1):
            u = paso / pasos
            self.datos.ctrl[:] = anterior + u**2 * (3 - 2 * u) * (siguiente - anterior)
            mj.mj_step(self.modelo, self.datos)
            if paso % cada == 0 or paso == pasos:
                yield self._medir(fase)


def puntuar_ciclo(objetivo: str, iniciales: dict[str, np.ndarray], muestras: list[Medicion]) -> dict:
    """Evalúa el agarre, la elevación, el apoyo, la liberación y la pieza vecina."""
    otra = next(nombre for nombre in PIEZAS if nombre != objetivo)
    final = muestras[-1]
    elevacion = max(muestra.posiciones[objetivo][2] for muestra in muestras) - iniciales[objetivo][2]
    error = float(np.linalg.norm(np.array(final.posiciones[objetivo][:2]) - DESTINO))
    movimiento_otra = max(np.linalg.norm(iniciales[otra] - muestra.posiciones[otra]) for muestra in muestras)
    doble = any(objetivo in muestra.contacto_doble for muestra in muestras)
    apoyada = objetivo in final.apoyo
    liberada = objetivo not in final.contacto_pinza
    return dict(
        exito=bool(
            doble and apoyada and liberada and elevacion >= 0.025 and error <= 0.012 and movimiento_otra <= 0.002
        ),
        elevacion_mm=round(float(elevacion) * 1000, 2),
        error_deposito_mm=round(error * 1000, 2),
        movimiento_otra_pieza_mm=round(float(movimiento_otra) * 1000, 2),
        contacto_ambos_dedos=doble,
        apoyada=apoyada,
        liberada=liberada,
    )
