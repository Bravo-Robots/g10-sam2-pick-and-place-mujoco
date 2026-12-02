"""Selección visual, control de la celda y registro de una demostración."""

import json
import shutil
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Protocol
from uuid import uuid4

import cv2
import numpy as np

from .correccion import (
    ObservacionInvalida,
    clic_recuperacion,
    coincide_tono,
    comprobar_correccion,
    hay_gemelo,
    proyectar,
    tono_visible,
)
from .manipulacion import ALTO, ANCHO, PASO, PIEZAS, TIEMPO_REVISION, Celda, Medicion, puntuar_ciclo
from .seguidores import Color, Flujo, Seguidor
from .verificacion_deposito import VerificadorDeposito, verificar_deposito

FPS = 10
PASOS_POR_IMAGEN = round(1 / (PASO * FPS))
IMAGENES_POR_MASCARA = FPS // 2
TIEMPO_DESPLAZAMIENTO = 0.2
DESPLAZAMIENTO_TARDIO = 0.4
TURQUESA = np.array([59, 228, 185])


def _mezclar(imagen: np.ndarray, mascara: np.ndarray, x: int | None = None, y: int | None = None) -> np.ndarray:
    cuadro = imagen.copy()
    cuadro[mascara] = (0.50 * imagen[mascara] + 0.50 * TURQUESA).astype(np.uint8)
    contornos, _ = cv2.findContours(mascara.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(cuadro, contornos, -1, (59, 228, 185), 2, cv2.LINE_AA)
    if x is not None and y is not None:
        cv2.drawMarker(cuadro, (x, y), (255, 255, 255), cv2.MARKER_CROSS, 15, 2, cv2.LINE_AA)
    return cuadro


def _iou(mascara: np.ndarray, referencia: np.ndarray) -> float:
    return float(np.count_nonzero(mascara & referencia) / max(1, np.count_nonzero(mascara | referencia)))


class SeguidorVisual(Protocol):
    """Interfaz para segmentar un clic y actualizar su máscara con RGB."""

    def seleccionar(self, imagen: np.ndarray, x: int, y: int) -> np.ndarray:
        """Establece el objetivo y devuelve su máscara."""

    def actualizar(self, imagen: np.ndarray) -> np.ndarray:
        """Estima la máscara en la nueva imagen."""


@dataclass(frozen=True)
class Seleccion:
    """Resultado del clic en coordenadas del banco y su vista previa."""

    coordenadas: np.ndarray
    vista: np.ndarray
    objetivo_evaluacion: str | None
    iou_inicial: float
    referencias: dict[str, Seguidor]
    area_mascara: int
    tono: int | None
    ambiguo: bool
    clic: tuple[int, int]
    reanuda_desde: str | None


class Demo:
    """Gestiona una selección y un ciclo por escena, para la web y la reproducción."""

    def __init__(
        self,
        referencia: Path,
        dispositivo: str,
        robot: str = "so101",
        *,
        lado_mm: float = 30,
        seguidor: SeguidorVisual | None = None,
    ) -> None:
        """Prepara el seguidor y la escena de manipulación."""
        if seguidor is None:
            from .seleccion_sam2 import SeleccionSam2

            seguidor = SeleccionSam2(dispositivo)
        self.seguidor = seguidor
        self.celda = Celda(referencia, robot, lado_mm=lado_mm)
        self.seleccion: Seleccion | None = None
        self.confirmacion_pendiente: str | None = None

    def reiniciar(self) -> None:
        """Cancela selecciones y devuelve la escena a su posición inicial."""
        self.confirmacion_pendiente = None
        self.seleccion = None
        self.celda.reiniciar()

    def seleccionar(self, x: int, y: int, *, confirmacion: str | None = None, gemelos: bool = False) -> Seleccion:
        """Segmenta un clic nuevo o una confirmación tras aparcar el brazo."""
        if not (0 <= x < ANCHO and 0 <= y < ALTO):
            raise ValueError("El punto queda fuera de la imagen.")
        if confirmacion is not None and confirmacion != self.confirmacion_pendiente:
            raise ValueError("La confirmación ya no está disponible. Reinicia y selecciona la pieza.")
        if confirmacion is None:
            self.reiniciar()
            self.celda.piezas_gemelas(gemelos)
        imagen = self.celda.imagen()
        mascara = self.seguidor.seleccionar(imagen, x, y)
        if not mascara[y, x]:
            raise ValueError("Marca el centro de una de las dos piezas.")
        punto = proyectar(self.celda, mascara)

        # Las máscaras de referencia identifican la pieza solo para puntuar la demo.
        ious = {nombre: _iou(mascara, verdad) for nombre, verdad in self.celda.mascaras_referencia().items()}
        objetivo, iou = max(ious.items(), key=lambda opcion: opcion[1])
        referencias = {seguidor.nombre: seguidor for seguidor in (Color(), Flujo())}
        for seguidor in referencias.values():
            seguidor.iniciar(imagen, mascara)
        tono = tono_visible(imagen, mascara)
        self.seleccion = Seleccion(
            punto,
            _mezclar(imagen, mascara, x, y),
            objetivo if iou >= 0.15 else None,
            iou,
            referencias,
            int(np.count_nonzero(mascara)),
            tono,
            hay_gemelo(self.celda, imagen, mascara, tono),
            (x, y),
            confirmacion,
        )
        self.confirmacion_pendiente = None
        self.celda.datos.time = 0
        return self.seleccion

    def movimiento(
        self,
        seleccion: Seleccion,
        control: dict,
        *,
        corregir: bool,
        desplazamiento_mm: tuple[float, float] = (0, 0),
        reducir_apertura: bool = True,
        robusto: bool = False,
        ajustar_altura: bool = True,
        recuperar: bool = True,
        momento: float = TIEMPO_DESPLAZAMIENTO,
        ocluir_revision: bool = False,
        intervencion: Callable[[], None] | None = None,
        eventos: list[dict] | None = None,
    ) -> Iterator[Medicion]:
        """Recorre el ciclo, revalida la visión y anota decisiones y transiciones."""
        robusto = robusto and corregir
        inicial_mm = (seleccion.coordenadas * 1000).tolist()
        apertura = self.celda.robot.apertura_recogida_rad if corregir and reducir_apertura else None
        control.update(
            modo="corregido" if corregir else "actual",
            xy_inicial_mm=inicial_mm,
            xy_mando_mm=inicial_mm,
        )
        if any(desplazamiento_mm) and seleccion.objetivo_evaluacion is None:
            raise ValueError("Selecciona una pieza válida para desplazarla en la prueba.")

        def evento(tipo: str, **datos: object) -> None:
            if eventos is not None:
                eventos.append({"evento": tipo, "t_sim_s": round(float(self.celda.datos.time), 3), **datos})

        def validar(imagen: np.ndarray, mascara: np.ndarray) -> np.ndarray:
            punto, distancia = comprobar_correccion(self.celda, mascara, seleccion.coordenadas, seleccion.area_mascara)
            if robusto and seleccion.tono is not None and not coincide_tono(imagen, mascara, seleccion.tono):
                raise ObservacionInvalida("La pieza no presenta el aspecto de la selección inicial.")
            control["desplazamiento_estimado_mm"] = distancia
            if apertura is not None:
                control["apertura_recogida_rad"] = apertura
            return punto

        def observar() -> np.ndarray | None:
            inicio = perf_counter()
            instante = round(float(self.celda.datos.time), 3)
            control["t_revision_s"] = instante
            diagnostico: dict = {"evento": "revision", "t_sim_s": instante}
            if eventos is not None:
                eventos.append(diagnostico)
            try:
                imagen = self.celda.imagen()
                if ocluir_revision and instante == TIEMPO_REVISION:
                    imagen[60:300, 240:440] = (59, 64, 69)
                    evento("occlusion_simulada")
                punto = validar(imagen, self.seguidor.actualizar(imagen))
            finally:
                control["revision_ms"] = (perf_counter() - inicio) * 1000
                diagnostico["latencia_ms"] = round(control["revision_ms"], 2)
            mando = np.asarray(control["xy_mando_mm"]) / 1000
            if np.linalg.norm(punto - mando) < 0.001:
                control.setdefault("revision", "sin_cambios")
                evento("consigna_confirmada")
                return None
            control.update(revision="ajustada", xy_mando_mm=(punto * 1000).tolist())
            evento("consigna_actualizada", xy_mm=control["xy_mando_mm"])
            return punto

        fase = None

        def registrar(muestra: Medicion) -> None:
            nonlocal fase
            if muestra.fase != fase:
                fase = muestra.fase
                evento("fase", fase=fase)

        def aparcar() -> Iterator[Medicion]:
            for muestra in self.celda.aparcar(PASOS_POR_IMAGEN):
                registrar(muestra)
                yield muestra

        def confirmar(motivo: str) -> None:
            control.update(revision="rechazada", recuperacion="requiere_clic", motivo=motivo)
            evento("confirmacion_requerida", motivo=motivo)

        evento(
            "seleccion",
            robot=self.celda.robot.nombre,
            corregir=corregir,
            robusto=robusto,
            ajustar_altura=robusto and ajustar_altura,
            recuperar=robusto and recuperar,
            clic=seleccion.clic,
            xy_mm=inicial_mm,
            confirmacion_de=seleccion.reanuda_desde,
        )
        try:
            for muestra in self.celda.ciclo(
                seleccion.coordenadas,
                PASOS_POR_IMAGEN,
                observar=observar if corregir else None,
                apertura_recogida_rad=apertura,
                segunda_revision=robusto,
                ajustar_altura=robusto and ajustar_altura,
            ):
                registrar(muestra)
                if round(muestra.tiempo, 3) == momento:
                    if any(desplazamiento_mm):
                        assert seleccion.objetivo_evaluacion is not None
                        self.celda.desplazar_pieza(seleccion.objetivo_evaluacion, *desplazamiento_mm)
                        control["t_desplazamiento_s"] = momento
                        evento("desplazamiento_simulado", xy_mm=desplazamiento_mm)
                    if intervencion is not None:
                        intervencion()
                yield muestra
        except ObservacionInvalida as error:
            evento("perdida_de_vision", motivo=str(error))
            if not (robusto and recuperar):
                control.update(revision="rechazada", motivo=str(error))
                return
            yield from aparcar()
            try:
                if seleccion.ambiguo:
                    raise ObservacionInvalida("Hay piezas de aspecto igual. Confirma la pieza con otro clic.")
                imagen = self.celda.imagen()
                x, y = clic_recuperacion(self.celda, imagen, seleccion.tono, seleccion.area_mascara)
                mascara = self.seguidor.seleccionar(imagen, x, y)
                punto = validar(imagen, mascara)
                for referencia in seleccion.referencias.values():
                    referencia.iniciar(imagen, mascara)
            except ObservacionInvalida as duda:
                confirmar(str(duda))
                return
            control.update(
                revision="ajustada",
                recuperacion="automatica",
                xy_mando_mm=(punto * 1000).tolist(),
            )
            evento("recuperacion_automatica", xy_mm=control["xy_mando_mm"])
            try:
                for muestra in self.celda.ciclo(
                    punto,
                    PASOS_POR_IMAGEN,
                    observar=observar,
                    apertura_recogida_rad=apertura,
                    segunda_revision=True,
                    ajustar_altura=ajustar_altura,
                ):
                    registrar(muestra)
                    yield muestra
            except ObservacionInvalida as segunda_perdida:
                evento("perdida_de_vision", motivo=str(segunda_perdida))
                yield from aparcar()
                confirmar("Se perdió la pieza de nuevo. Confírmala con otro clic.")

    def ejecutar(
        self,
        destino: Path,
        *,
        corregir: bool = False,
        desplazamiento_mm: tuple[float, float] = (0, 0),
        reducir_apertura: bool = True,
        robusto: bool = True,
        momento: float = TIEMPO_DESPLAZAMIENTO,
        ocluir_revision: bool = False,
    ) -> dict:
        """Ejecuta el ciclo, guarda el vídeo y las mediciones y consume la selección."""
        seleccion = self.seleccion
        if seleccion is None:
            raise ValueError("Selecciona una pieza antes de iniciar el ciclo.")
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            raise RuntimeError("Instala FFmpeg para grabar el ciclo.")
        self.seleccion = None
        destino.mkdir(parents=True, exist_ok=True)
        ciclo_id = uuid4().hex
        registros = destino / "eventos"
        registros.mkdir(exist_ok=True)
        eventos: list[dict] = []
        if seleccion.reanuda_desde is not None:
            desplazamiento_mm = (0, 0)
            ocluir_revision = False
        parcial = destino / "ciclo.tmp.mp4"
        pos_iniciales = {nombre: self.celda.datos.body(nombre).xpos.copy() for nombre in PIEZAS}
        traza = []
        muestras = []
        comparativa = None
        tiempo_comparativa = None
        control: dict = {}
        verificacion: dict = {"estado": "no_evaluada"}
        verificador = None
        if robusto and corregir and seleccion.tono is not None:
            verificador = VerificadorDeposito(self.celda, self.celda.imagen(), seleccion.tono, seleccion.area_mascara)
        cierre_visual = None
        comando = [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            f"{ANCHO * 2}x{ALTO}",
            "-framerate",
            str(FPS),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(parcial),
        ]
        try:
            with subprocess.Popen(comando, stdin=subprocess.PIPE) as video:
                assert video.stdin is not None
                previa = seleccion.vista
                inicio = self._cuadro(previa, self.celda.imagen("general"), "SELECCION", 0.0).tobytes()
                for _ in range(FPS):
                    video.stdin.write(inicio)
                movimiento = self.movimiento(
                    seleccion,
                    control,
                    corregir=corregir,
                    desplazamiento_mm=desplazamiento_mm,
                    reducir_apertura=reducir_apertura,
                    robusto=robusto,
                    momento=momento,
                    ocluir_revision=ocluir_revision,
                    eventos=eventos,
                )
                for indice, medicion in enumerate(movimiento, start=1):
                    muestras.append(medicion)
                    preagarre = medicion.fase in ("Aproximación", "Retirada de visión")
                    if indice % IMAGENES_POR_MASCARA == 0 and not (robusto and corregir and preagarre):
                        imagen = self.celda.imagen()
                        mascaras = {"sam2": self.seguidor.actualizar(imagen)}
                        mascaras.update(
                            {nombre: seguidor.actualizar(imagen) for nombre, seguidor in seleccion.referencias.items()}
                        )
                        previa = _mezclar(imagen, mascaras["sam2"])
                        verdad = self.celda.mascaras_referencia()
                        ious = {
                            metodo: {nombre: round(_iou(mascara, real), 3) for nombre, real in verdad.items()}
                            for metodo, mascara in mascaras.items()
                        }
                        tiempo = round(medicion.tiempo, 3)
                        if medicion.fase == "Estabilización":
                            if verificador is None:
                                verificacion = verificar_deposito(self.celda, mascaras["sam2"], seleccion.area_mascara)
                            else:
                                verificacion, mascara_visual = verificador.comprobar(imagen, mascaras["sam2"])
                                cierre_visual = _mezclar(imagen, mascara_visual)
                            verificacion["t_s"] = tiempo
                        traza.append(
                            {
                                "t_s": tiempo,
                                "fase": medicion.fase,
                                "iou": ious["sam2"],
                                "visibilidad_px": {nombre: int(real.sum()) for nombre, real in verdad.items()},
                                "referencias": {metodo: ious[metodo] for metodo in seleccion.referencias},
                            }
                        )
                        if medicion.fase == "Estabilización" and comparativa is None:
                            comparativa = self._comparativa(imagen, mascaras, ious, seleccion.objetivo_evaluacion)
                            tiempo_comparativa = tiempo
                    vista = self.celda.imagen("general")
                    fase = medicion.fase.upper().translate(str.maketrans("Ó", "O"))
                    if control.get("revision") == "ajustada" and 0.3 < medicion.tiempo < 1.1:
                        fase = f"AJUSTE XY: {control['desplazamiento_estimado_mm']:.1f} MM"
                    cuadro = self._cuadro(previa, vista, fase, medicion.tiempo)
                    video.stdin.write(cuadro.tobytes())
                if verificacion["estado"] != "no_evaluada":
                    estado = (
                        "DEPOSITO VISIBLE EN B"
                        if verificacion["estado"] == "confirmado"
                        else "REVISION VISUAL PENDIENTE"
                    )
                    cierre = self._cuadro(
                        previa if cierre_visual is None else cierre_visual,
                        self.celda.imagen("general"),
                        estado,
                        self.celda.datos.time,
                    ).tobytes()
                    for _ in range(FPS):
                        video.stdin.write(cierre)
                if control.get("revision") == "rechazada":
                    mensaje = (
                        "CONFIRMA CON OTRO CLIC" if control.get("recuperacion") == "requiere_clic" else "CICLO DETENIDO"
                    )
                    pausa = self._cuadro(
                        self.celda.imagen(), self.celda.imagen("general"), mensaje, self.celda.datos.time
                    ).tobytes()
                    for _ in range(FPS):
                        video.stdin.write(pausa)
                video.stdin.close()
                if video.wait():
                    raise RuntimeError("FFmpeg no pudo codificar el ciclo.")
            resultado = {
                "robot": self.celda.robot.nombre,
                "ciclo_id": ciclo_id,
                "tiempo_comparativa_s": tiempo_comparativa,
                "control": control,
                "verificacion_visual": verificacion,
            } | self._resultado(seleccion, pos_iniciales, muestras, traza)
            eventos.append(
                {
                    "evento": "resultado",
                    "t_sim_s": round(float(self.celda.datos.time), 3),
                    "exito": resultado["exito"],
                    "verificacion_visual": verificacion["estado"],
                    "metodo_visual": verificacion.get("metodo"),
                }
            )
            parcial.replace(destino / "ciclo.mp4")
            if comparativa is not None:
                cv2.imwrite(str(destino / "comparativa.png"), cv2.cvtColor(comparativa, cv2.COLOR_RGB2BGR))
            (destino / "resultado.json").write_text(
                json.dumps(resultado, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            if control.get("recuperacion") == "requiere_clic":
                self.confirmacion_pendiente = ciclo_id
            return resultado
        except (ValueError, RuntimeError, OSError) as error:
            eventos.append({"evento": "error", "t_sim_s": round(float(self.celda.datos.time), 3), "motivo": str(error)})
            raise
        finally:
            (registros / f"{ciclo_id}.jsonl").write_text(
                "".join(json.dumps(evento, ensure_ascii=False) + "\n" for evento in eventos), encoding="utf-8"
            )
            parcial.unlink(missing_ok=True)
            if self.confirmacion_pendiente is None:
                self.celda.reiniciar()

    def _cuadro(self, cenital: np.ndarray, general: np.ndarray, fase: str, tiempo: float) -> np.ndarray:
        cuadro = np.hstack((cenital, general))
        cuadro[:43] = (16, 23, 32)
        cuadro[-44:] = (16, 23, 32)
        for texto, punto in (
            ("CAMARA CENITAL  /  SAM 2.1", (16, 29)),
            (f"{self.celda.robot.nombre}  /  SIMULACION MUJOCO", (ANCHO + 16, 29)),
            (fase, (16, ALTO - 15)),
            (f"{tiempo:04.1f} s", (ANCHO + 16, ALTO - 15)),
        ):
            cv2.putText(cuadro, texto, punto, cv2.FONT_HERSHEY_SIMPLEX, 0.62, (230, 238, 241), 1, cv2.LINE_AA)
        return cuadro

    @staticmethod
    def _comparativa(
        imagen: np.ndarray, mascaras: dict[str, np.ndarray], ious: dict[str, dict[str, float]], objetivo: str | None
    ) -> np.ndarray:
        paneles = []
        nombres = {"sam2": "SAM 2.1 tiny", "color": "Color", "flujo": "Flujo optico"}
        for metodo, mascara in mascaras.items():
            cuadro = _mezclar(imagen, mascara)
            cuadro[:43] = (16, 23, 32)
            valor = ious[metodo].get(objetivo)
            titulo = nombres[metodo] if valor is None else f"{nombres[metodo]}   /   IoU {valor:.2f}"
            cv2.putText(cuadro, titulo, (16, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.74, (230, 238, 241), 1, cv2.LINE_AA)
            paneles.append(cuadro)
        return np.hstack(paneles)

    @staticmethod
    def _resultado(
        seleccion: Seleccion, iniciales: dict[str, np.ndarray], muestras: list[Medicion], traza: list[dict]
    ) -> dict:
        objetivo = seleccion.objetivo_evaluacion
        datos = {
            "objetivo": objetivo,
            "estimacion_xy_mm": (seleccion.coordenadas * 1000).round(2).tolist(),
            "iou_inicial": round(seleccion.iou_inicial, 3),
            "seguimiento": traza,
            "exito": False,
        }
        if objetivo is None:
            return datos
        datos.update(puntuar_ciclo(objetivo, iniciales, muestras))
        return datos
