# Seguimiento persistente del objeto objetivo en manipulación

**English summary.** Select a target once and keep its mask while the camera moves, the object is occluded or leaves the view, identical objects pass by, or lighting changes. This repository contains a MuJoCo benchmark with ground-truth masks, three classical reference trackers, a frame-by-frame SAM 2.1 adapter, metrics and tests. Only development figures exist; **no confirmatory results yet**.

Proyecto G10. Todo el material es **simulación**.

## Estado

| Parte | Estado |
| --- | --- |
| Escena, once condiciones y máscaras verdaderas | Hecho |
| Seguidores de referencia: `estatico`, `color`, `flujo` | Hecho |
| Métricas, evaluación y grabación | Hecho |
| [Protocolo](docs/protocolo.md) | Congelado el 30/11/2026 |
| SAM 2.1 `tiny` fotograma a fotograma | Hecho; coincide con el modo oficial en la prueba |
| Cinco condiciones difíciles | Hechas; solo una degrada a SAM 2.1 en 0,05 o más |
| Estudio confirmatorio (330 secuencias) | Pendiente de ejecutar; sin resultados |
| Integración continua en Linux, sin GPU | Superada en la PR #1; las pruebas de SAM 2.1 se omiten allí |
| Licencia | [MIT](LICENSE) para el código de este repositorio; SAM 2.1 conserva la suya |
| Interfaz web | Pendiente |
| Tarea de manipulación con el brazo | Pendiente |

## Cifras de desarrollo

**No son resultados del estudio:** cuatro semillas de desarrollo, usadas también para ajustar las escenas. IoU medio con ausencias (en los fotogramas sin objetivo vale 1 si no se marca nada). Fuente: [`docs/evidencia/desarrollo/evaluacion.json`](docs/evidencia/desarrollo/evaluacion.json).

| Condición | `estatico` | `color` | `flujo` | `sam2` |
| --- | ---: | ---: | ---: | ---: |
| `estable` | 0,831 | 0,768 | 0,833 | 0,988 |
| `movimiento` | 0,262 | 0,745 | 0,845 | 0,987 |
| `oclusion` | 0,259 | 0,808 | 0,480 | 0,980 |
| `salida` | 0,217 | 0,800 | 0,577 | 0,990 |
| `distractores` | 0,814 | 0,599 | 0,682 | 0,988 |
| `luz` | 0,831 | 0,694 | 0,783 | 0,988 |
| `degradada` | 0,262 | 0,378 | 0,878 | 0,970 |
| `pequeno` | 0,126 | 0,698 | 0,697 | 0,929 |
| `camuflaje` | 0,262 | 0,018 | 0,873 | 0,965 |
| `cruce` | 0,292 | 0,491 | 0,544 | 0,988 |
| `oculto` | 0,203 | 0,862 | 0,729 | 0,993 |

Condiciones difíciles frente a su referencia. Los niveles se [registraron en local antes de ejecutar SAM 2](docs/decisiones.md); ese registro se publicó junto con los resultados, así que el historial de Git no acredita el orden:

| Condición difícil | Referencia | Caída de SAM 2.1 | Intervalo 95 % |
| --- | --- | ---: | --- |
| `degradada` | `movimiento` | 0,017 | 0,014 a 0,023 |
| `pequeno` | `movimiento` | 0,058 | 0,054 a 0,062 |
| `camuflaje` | `movimiento` | 0,022 | 0,013 a 0,031 |
| `cruce` | `estable` | 0,000 | -0,001 a 0,002 |
| `oculto` | `oclusion` | -0,013 | -0,020 a -0,006 |

- **Solo `pequeno` alcanza la caída de 0,05** que fija H3. Parte puede deberse a la métrica: en un objeto pequeño, un píxel de error en el borde resta más IoU. Con estas cifras no se separa de un seguimiento peor.
- `cruce` no afecta a SAM 2.1. El gemelo solo lo tapa en parte; una oclusión total en el cruce no se ha probado.
- `degradada` y `camuflaje` bajan a SAM 2.1 poco, aunque de forma constante en las cuatro semillas. `color` deja de funcionar con camuflaje.
- La ventaja de SAM 2.1 sobre el mejor de los otros va de 0,091 a 0,444, positiva en las once condiciones.
- En `salida`, `color` recupera el objetivo en las cuatro secuencias, igual que SAM 2.1; en `oculto`, en tres de cuatro.
- Memoria máxima reservada por PyTorch con SAM 2.1 `tiny`: 663 MiB.
- Latencia de SAM 2.1: del orden de 120 a 160 ms por fotograma, **siempre medida con la GPU compartida con otros trabajos**. Falta medirla con el equipo libre.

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

- [Protocolo](docs/protocolo.md): condiciones, métricas e hipótesis propuestas.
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
