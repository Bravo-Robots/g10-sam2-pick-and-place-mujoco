# G10 · Células de manipulación visual

La misma cámara cenital y el mismo clic se usan con el **SO-101** y con el **brazo derecho del OpenArm v2**.
SAM 2.1 segmenta el clic y el centro de la máscara se proyecta sobre el plano conocido de la cara superior del
cubo. Cada brazo resuelve su propia trayectoria de aproximación, agarre, traslado y suelta. MuJoCo aplica
dinámica de contacto entre los dedos y el cubo. Durante el ciclo, SAM 2.1 sigue la pieza y registra sus máscaras
cada 0,5 s. La interfaz permite mantener la consigna inicial o actualizarla con una segunda vista antes del descenso.
[Protocolo y resultados de la corrección](../docs/correccion-preagarre.md)

## Abrir la interfaz

Desde la raíz del repositorio, con el entorno y los modelos preparados:

```bash
MUJOCO_GL=egl .venv/bin/python -m seguimiento.web
```

Abre [la demo local](http://127.0.0.1:8765). Elige el brazo, pulsa sobre una pieza y selecciona **Iniciar ciclo**.
La grabación y los resultados de la última ejecución de cada brazo se guardan en `salidas/web/`. En el equipo
de referencia la inferencia corre en CPU y el tiempo de grabación depende de la carga del equipo. La cámara comprueba la máscara en B al aparcar.
[Estados de la comprobación visual](../docs/comprobacion-deposito.md)

La demo ofrece tres modos: corrección con recuperación, corrección de una sola revisión y
consigna inicial del clic. Para desplazar la pieza tras la primera revisión, elige esa incidencia y
un desplazamiento distinto de cero. Para probar una oclusión, selecciona la incidencia antes de
marcar el cubo. Con gemelos, usa la imagen del brazo aparcado para confirmar la pieza y volver a
iniciar el ciclo. Cada grabación ofrece su propio diagnóstico JSONL, también disponible localmente
en `salidas/web/<brazo>/eventos/`. Cuando se reanuda el ciclo, el campo `confirmacion_de`
enlaza el diagnóstico anterior. Cada vídeo conserva su enlace tras ejecutar otro ciclo.
Si cambias la selección desde otra pestaña, la anterior vuelve a cargar la escena al intentar
dar una orden. Tras aparcar el brazo, la cámara comprueba si ha aparecido
una pieza estable en el destino. [Validación de los dos brazos](../docs/resultados-cierre.md).

### Entorno y modelos

En Linux con Python 3.11, FFmpeg y una biblioteca gráfica compatible con MuJoCo:

```bash
uv venv --python 3.11
source .venv/bin/activate
uv pip install -r requirements-manipulacion.txt
uv pip install --index-url https://download.pytorch.org/whl/cpu torch==2.7.1 torchvision==0.22.1 pillow
uv pip install hydra-core==1.3.2 iopath==0.1.10 setuptools wheel tqdm
SAM2_BUILD_CUDA=0 uv pip install --no-build-isolation --no-deps \
  'sam-2 @ git+https://github.com/facebookresearch/sam2@2b90b9f5ceec907a1c18123530e92e794ad901a4'
```

Guarda `sam2.1_hiera_tiny.pt` en `modelos/` siguiendo la [ficha de pesos](../docs/modelos-y-datos.md).
Coloca cada archivo MJCF con su carpeta vecina `assets`. En este equipo se enlazan las copias ya descargadas.

| Carpeta | Archivo | Procedencia |
| --- | --- | --- |
| `modelos/so101/` | `so101_new_calib.xml` | [G15 · Diseno_R02/referencia](https://github.com/david2526IA/g15-so101-teleoperacion-gestual-agarre-deposito/tree/main/Diseno_R02/referencia), con licencia y atribución del modelo original |
| `modelos/openarm/` | `openarm_bimanual.xml` | [Enactic · openarm_mujoco, v2](https://github.com/enactic/openarm_mujoco/tree/396c88d87fc7eb485e4497ac043c4d95f526139e/v2), Apache 2.0 |

En una instalación limpia, descarga las versiones de referencia fijadas y conserva la estructura
de sus mallas. Los valores SHA-256 de los dos XML coinciden con los del banco evaluado.

```bash
bash scripts/preparar_modelos.sh
```

`--robot openarm` selecciona OpenArm al arrancar. `--modelo` permite especificar otra ruta MJCF para el brazo
elegido. En Linux con renderizado por software, prueba `MUJOCO_GL=osmesa LP_NUM_THREADS=4`.
Si el entorno tiene PyTorch con CUDA, puedes seleccionar `--dispositivo cuda`.

## Escenario y fuentes editables

- **Bancada.** Tablero de 500 × 380 × 18 mm, bastidor de perfiles, patas con apoyos de goma, superficie de
  trabajo marcada, tornillería y un soporte en voladizo para cámara y luz. El OpenArm añade pedestal y brida.
- **Óptica.** Cámara RGB de 640 × 480 con 46° de apertura vertical, perpendicular al tablero y a 382 mm de su
  superficie. En la demo, el plano de localización está a la altura de cubos de 30 mm y la cámara tiene calibración ideal.
- **Brazos.** Las mallas visibles, la cadena articular y sus límites proceden de los MJCF indicados. El OpenArm
  conserva su pinza de dos dedos acoplados. En la escena se ajustan el montaje y las superficies de contacto de
  los dedos. El OpenArm utiliza compensación de gravedad en MuJoCo. Los renders de Blender usan la pose
  exportada de un agarre ejecutado en el simulador.
- **Archivos.** En `salidas/diseno/` queda un archivo de Blender con dos escenas en metros, dos conjuntos
  FreeCAD en milímetros con las mallas del brazo, dos STEP de la bancada y un render de cada variante.
  Los STEP contienen los sólidos del utillaje. El CAD describe la instalación de simulación y requiere
  comprobación mecánica antes de fabricar.

La siguiente secuencia regenera el diseño desde la raíz. Requiere Blender y un Python que pueda importar los módulos de FreeCAD.

```bash
MUJOCO_GL=egl .venv/bin/python -m diseno.exportar_mujoco salidas/diseno/intercambio
python diseno/freecad.py salidas/diseno/intercambio salidas/diseno
blender -b --python-exit-code 1 -P diseno/blender.py -- salidas/diseno/intercambio salidas/diseno
```

## Medición y vídeo

Cada ciclo tiene éxito si se detecta contacto con ambos dedos, la pieza sube al menos 25 mm, acaba apoyada y
liberada a menos de 12 mm del centro de la zona verde y la otra se mueve como máximo 2 mm. Las máscaras y
posiciones de referencia del simulador se usan para medir. El controlador recibe la coordenada del clic
convertida a partir de la máscara estimada.


| Brazo | Pieza | Elevación máxima | Error de depósito | Telemetría |
| --- | --- | ---: | ---: | --- |
| SO-101 | Azul | 77,41 mm | 4,33 mm | [JSON](../docs/evidencia/manipulacion/so101_azul.json) |
| SO-101 | Naranja | 75,24 mm | 4,97 mm | [JSON](../docs/evidencia/manipulacion/so101_naranja.json) |
| OpenArm v2 | Azul | 79,27 mm | 0,54 mm | [JSON](../docs/evidencia/manipulacion/openarm_azul.json) |
| OpenArm v2 | Naranja | 79,20 mm | 1,60 mm | [JSON](../docs/evidencia/manipulacion/openarm_naranja.json) |

Los cuatro ciclos cumplieron los criterios. La pieza vecina se desplazó un máximo de 0,12 mm.
SAM 2.1 recuperó la máscara al apartarse el brazo en tres ciclos. En el ciclo del SO-101 con el cubo naranja,
la pieza volvió a estar visible y SAM 2.1 no recuperó su máscara.

Los dos seguidores de referencia se inician con la máscara seleccionada por SAM 2.1 y reciben los mismos
fotogramas. `resultado.json` registra el IoU por cada pieza y método. `comparativa.png` muestra el fotograma
de los 10,5 s, tras aparcar el brazo. La telemetría registra cuántos píxeles de la pieza son visibles. Estas mediciones son exploratorias y corresponden a esta bancada. El
[estudio confirmatorio](../docs/protocolo.md) usa escenas y protocolo propios.

```bash
for robot in so101 openarm; do
  MUJOCO_GL=egl .venv/bin/python -m seguimiento.web --robot "$robot" \
    --grabar 335 231 --salida "salidas/verificacion/$robot/azul"
  MUJOCO_GL=egl .venv/bin/python -m seguimiento.web --robot "$robot" \
    --grabar 360 122 --salida "salidas/verificacion/$robot/naranja"
done
.venv/bin/python -m diseno.video salidas/verificacion salidas/diseno salidas/diseno/G10_demostracion.mp4
```
