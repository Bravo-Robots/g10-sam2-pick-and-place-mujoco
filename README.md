# G10 · Recogida y depósito con SAM 2.1, SO-101 y OpenArm v2 en MuJoCo

**Autor** · [Bravo Robots](https://github.com/Bravo-Robots)

Selecciona una pieza en la cámara y sigue el ciclo de recogida y depósito de dos brazos simulados en
MuJoCo. La demo permite desplazar la pieza tras el clic, corregir la trayectoria antes del agarre y
comprobar su depósito con la cámara. Si se pierde la pieza, el brazo se retira, vuelve a observar
y pide otro clic cuando la cámara no distingue cuál es.

![OpenArm v2 con apertura original y reducida al recoger junto a otra pieza](docs/evidencia/publicacion/media/agarre-piezas-cercanas.webp)

[Vídeo de las piezas cercanas](docs/evidencia/publicacion/media/agarre-piezas-cercanas.mp4) · [Comparativa de la corrección XY](docs/evidencia/publicacion/media/correccion-visual.mp4) · [Instalar y abrir la demo](diseno/README.md#abrir-la-interfaz)

## Resultados de la manipulación

La comparación de **208 intentos** midió cuatro variantes en las mismas 52 condiciones.
Los depósitos completos pasaron de **25/52** con una revisión a **30/52** con la segunda
revisión, **36/52** al añadir recuperación y **44/52** al ajustar la altura. Los ocho casos
ambiguos terminaron con la pinza abierta a la espera de un nuevo clic.
[Resultados y aporte de cada mejora](docs/resultados-ablacion.md) ·
[Validación en la web y vídeos](docs/resultados-cierre.md) ·
[Datos en Hugging Face](https://huggingface.co/datasets/bravo-robots/g10-sam2-pick-and-place-mujoco).

Se probaron 252 ciclos con dos brazos, tres estrategias y 84 condiciones. En los 80 casos con movimiento
después del clic, el éxito pasó de **45/80** con la consigna inicial a **76/80** con corrección XY y a
**80/80** con la corrección y la apertura ajustada del OpenArm. El ensayo usa cubos simulados de 30 mm.

[Datos y protocolo de la apertura ajustada](docs/apertura-recogida.md) · [Primera comparación de la corrección XY](docs/correccion-preagarre.md) · [Comprobación de depósito mediante cámara](docs/comprobacion-deposito.md)

**English summary.** G10 benchmarks causal video segmentation with SAM 2.1 and contact-based pick and
place in MuJoCo using SO-101 and OpenArm v2. The release includes the frozen 330-sequence study, a
reproducible robot benchmark, and a local web demo with pre-grasp visual recovery.

## Estado

| Parte | Estado |
| --- | --- |
| Escena, once condiciones y máscaras verdaderas | Hecho |
| Seguidores de referencia: `estatico`, `color`, `flujo` | Hecho |
| Métricas, evaluación y grabación | Hecho |
| [Protocolo](docs/protocolo.md) | Congelado el 30/11/2026 |
| SAM 2.1 `tiny` fotograma a fotograma | Hecho; coincide con el modo oficial en la prueba |
| Cinco condiciones difíciles | Hechas |
| Estudio confirmatorio (330 secuencias) | Hecho: H1 y H3 apoyadas, H2 no |
| Integración continua en Linux, sin GPU | Estilo, ciclo nominal y fallos de visión con los dos modelos MuJoCo |
| Licencia | [MIT](LICENSE) para el código de este repositorio; SAM 2.1 conserva la suya |
| Interfaz web | Selección por clic o teclado, perturbación, recuperación visual y diagnóstico por ciclo |
| Tarea de manipulación | Recogida y depósito en MuJoCo con SO-101 y brazo derecho de OpenArm v2 |

## Evaluación reproducible de la célula

La evaluación añade 40 casos de vídeo, 40 intentos guiados por clic, 108 ciclos factoriales de contacto
y 24 pruebas adversas. Compara cuatro seguidores, tres ablaciones de SAM 2.1 y conserva métricas por
fotograma. [Informe experimental base](docs/evidencia/publicacion/informe-evaluacion-base.pdf) · [Protocolos y reproducción](docs/replicar-evaluacion.md)

## Estudio confirmatorio de seguimiento

Estudio confirmatorio con protocolo congelado antes de medir: 330 secuencias simuladas, 30 por condición. IoU medio con ausencias (1 = perfecto).

![IoU medio por condición y seguidor, con intervalos](docs/evidencia/confirmatorio/iou.png)

| Condición | `estatico` | `color` | `flujo` | `sam2` |
| --- | ---: | ---: | ---: | ---: |
| `estable` | 0,851 | 0,750 | 0,839 | 0,987 |
| `movimiento` | 0,264 | 0,725 | 0,833 | 0,986 |
| `oclusion` | 0,280 | 0,736 | 0,488 | 0,981 |
| `salida` | 0,231 | 0,791 | 0,574 | 0,962 |
| `distractores` | 0,832 | 0,498 | 0,704 | 0,980 |
| `luz` | 0,851 | 0,727 | 0,834 | 0,987 |
| `degradada` | 0,264 | 0,300 | 0,849 | 0,973 |
| `pequeno` | 0,094 | 0,707 | 0,691 | 0,934 |
| `camuflaje` | 0,264 | 0,017 | 0,846 | 0,954 |
| `cruce` | 0,258 | 0,529 | 0,612 | 0,988 |
| `oculto` | 0,210 | 0,835 | 0,733 | 0,994 |

| Hipótesis | Veredicto |
| --- | --- |
| H1: SAM 2.1 supera a la mejor referencia en las once condiciones | **Apoyada** (ventaja de 0,107 a 0,376) |
| H2: recupera el objetivo en más secuencias que cada referencia | **No apoyada**: tras salir del encuadre, `color` recupera 29 de 30 y SAM 2.1, 28 |
| H3: alguna condición difícil lo degrada en 0,05 o más | **Apoyada por muy poco**: solo el objeto pequeño, 0,052 (0,049 a 0,055) |

Intervalos, análisis secundario, fallos y límites: [discusión](docs/discusion.md). Las referencias son métodos clásicos sencillos y todo es simulación: no permite sacar conclusiones sobre imágenes reales ni frente a otros seguidores aprendidos.

Las cifras de desarrollo previas se conservan en [`docs/evidencia/desarrollo/`](docs/evidencia/desarrollo/evaluacion.json) y no forman parte de estos resultados.

## Ejecutar

Probado en Windows con Python 3.11. En Linux sin pantalla, define `MUJOCO_GL=egl` u `osmesa`.

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

```powershell
.\.venv\Scripts\python.exe -m seguimiento evaluar --salida salidas\desarrollo.json
```

```powershell
.\.venv\Scripts\python.exe -m seguimiento grabar --condicion oclusion
```

### Estudio confirmatorio

Necesita SAM 2.1 y unas dos horas en el portátil de referencia. Se niega a empezar si algún fichero congelado ha cambiado y, si se interrumpe, continúa donde estaba.

```powershell
.\.venv\Scripts\python.exe -m seguimiento estudio
```

La figura se regenera desde los datos guardados (necesita `requirements-figuras.txt`):

```powershell
.\.venv\Scripts\python.exe -m seguimiento.figuras
```

### Añadir SAM 2.1

Necesita una GPU NVIDIA y varios gigabytes. Los pasos de instalación están al principio de [`requirements-sam2.txt`](requirements-sam2.txt); **no se han probado tal cual en un entorno limpio**. Los pesos se descargan aparte (ver [modelos y datos](docs/modelos-y-datos.md)).

```powershell
.\.venv\Scripts\python.exe -m seguimiento evaluar --seguidores estatico color flujo sam2
```

`grabar` escribe en `salidas/` un vídeo y un mosaico: contorno verde, verdad; relleno magenta, estimación.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Documentación

- [Protocolo](docs/protocolo.md): condiciones, métricas e hipótesis, congelado antes de medir.
- [Resultados y discusión](docs/discusion.md)
- [Arquitectura](docs/arquitectura.md)
- [Decisiones](docs/decisiones.md)
- [Modelos y datos](docs/modelos-y-datos.md)
- [Cambios](CHANGELOG.md)
- [Diseño de las células y evidencias](diseno/README.md)
- [Atribución y licencias](docs/licencias/README.md)
- [Preparar la publicación](docs/publicacion.md)

## Límites del estudio confirmatorio

- Imágenes sintéticas; desenfoque y ruido solo en `degradada` y de forma aproximada. Colores planos.
- Los objetos se colocan fotograma a fotograma, sin física de contacto ni robot.
- La máscara inicial es la verdadera; no se simula el error de quien señala el objeto.
- El adaptador usa partes internas del predictor de SAM 2: otro commit puede romperlo, y la prueba de equivalencia lo detectaría.
