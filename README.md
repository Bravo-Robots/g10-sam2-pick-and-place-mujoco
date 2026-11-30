# Seguimiento persistente del objeto objetivo en manipulación

**English summary.** Select a target once and keep its mask while the camera moves, the object is occluded or leaves the view, identical objects pass by, or lighting changes. This repository contains a MuJoCo benchmark with ground-truth masks, three classical reference trackers, a frame-by-frame SAM 2.1 adapter, metrics and tests. A preregistered study over 330 simulated sequences is complete: SAM 2.1 tiny beat the best classical reference in all eleven conditions, but did not recover the target more often than a colour tracker after it left the view.

Proyecto G10. Todo el material es **simulación**.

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
| Integración continua en Linux, sin GPU | Superada en la PR #1; las pruebas de SAM 2.1 se omiten allí |
| Licencia | [MIT](LICENSE) para el código de este repositorio; SAM 2.1 conserva la suya |
| Interfaz web | Pendiente |
| Tarea de manipulación con el brazo | Pendiente |

## Resultados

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
- [Encargo de diseño](diseno/ENCARGO.md), para una pasada visual posterior

## Límites

- Imágenes sintéticas; desenfoque y ruido solo en `degradada` y de forma aproximada. Colores planos.
- Los objetos se colocan fotograma a fotograma, sin física de contacto ni robot.
- La máscara inicial es la verdadera; no se simula el error de quien señala el objeto.
- El adaptador usa partes internas del predictor de SAM 2: otro commit puede romperlo, y la prueba de equivalencia lo detectaría.
