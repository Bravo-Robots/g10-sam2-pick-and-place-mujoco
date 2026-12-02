---
license: mit
pretty_name: "G10 · Recogida y depósito con SAM 2.1, SO-101 y OpenArm v2 en MuJoCo"
language:
- es
tags:
- robotics
- mujoco
- synthetic
- evaluation
- sam2
configs:
- config_name: confirmatorio
  default: true
  data_files:
  - split: test
    path: data/confirmatorio.csv
- config_name: contacto
  data_files:
  - split: test
    path: data/contacto.csv
- config_name: limites
  data_files:
  - split: test
    path: data/limites.csv
- config_name: integracion
  data_files:
  - split: test
    path: data/integracion.csv
- config_name: seguimiento
  data_files:
  - split: test
    path: data/secuencias.csv
- config_name: fotogramas
  data_files:
  - split: test
    path: data/fotogramas.csv
- config_name: correccion_xy
  data_files:
  - split: test
    path: data/correccion-xy.csv
- config_name: apertura
  data_files:
  - split: test
    path: data/apertura-reducida.csv
- config_name: verificacion_visual
  data_files:
  - split: test
    path: data/verificacion_visual.csv
- config_name: recuperacion
  data_files:
  - split: test
    path: data/recuperacion-reservada.csv
- config_name: recuperacion_regresion
  data_files:
  - split: test
    path: data/recuperacion-regresion.csv
- config_name: recuperacion_nuevos
  data_files:
  - split: test
    path: data/recuperacion-nuevos.csv
- config_name: ablacion_control
  data_files:
  - split: test
    path: data/ablacion-control.csv
---

# G10 · Recogida y depósito con SAM 2.1, SO-101 y OpenArm v2 en MuJoCo

**David y Bravo Robots** · MuJoCo con SO-101 y OpenArm v2 · Código de referencia `{{REVISION}}`

Datos sintéticos de segmentación causal y recogida y depósito de cubos. La serie de manipulación
compara el clic inicial, la corrección XY, la apertura ajustada del OpenArm y la recuperación visual.
El seguidor usa SAM 2.1 Hiera-Tiny preentrenado.

![Apertura original y reducida en el OpenArm](media/agarre-piezas-cercanas.webp)

| Configuración | Filas | Unidad |
| --- | ---: | --- |
| confirmatorio | 1.320 | 330 secuencias × 4 seguidores |
| contacto | 108 | Ciclo con posición conocida |
| limites | 24 | Prueba adversa de manipulación |
| integracion | 40 | Ciclo con selección visual |
| seguimiento | 192 | Resumen por secuencia y método, incluidas las ablaciones |
| fotogramas | 4.048 | Medición individual por método y fotograma |
| correccion_xy | 104 | Primera comparación pareada |
| apertura | 252 | Tres modos, casos axiales y diagonales |
| verificacion_visual | 4 | Comprobación de la máscara en B |
| recuperacion | 56 | Comparación de la v0.3.0 con cambios de geometría y pérdida de visión |
| recuperacion_regresion | 56 | Mismas condiciones, repetidas con la altura calibrada de la v0.3.1 |
| recuperacion_nuevos | 48 | Condiciones nuevas evaluadas con la v0.3.1 |
| ablacion_control | 208 | 52 condiciones con cuatro variantes del ciclo |

La tabla de apertura amplía la comparación de corrección XY y vuelve a evaluar parte de sus condiciones.
`exito` usa el criterio físico del protocolo, incluido el límite de 2 mm de desplazamiento de la pieza
vecina. `estado_visual` describe la máscara del seguidor al final del ciclo. El registro `test` indica el uso
de estas tablas para evaluación. Las escenas son simuladas y usan una cámara calibrada ideal. La tabla
de recuperación incluye cubos de 27, 30 y 33 mm; las pruebas anteriores usan cubos de 30 mm.

- [Informe experimental base](documentacion/informe-evaluacion-base.pdf) · [Estudio confirmatorio completo](documentacion/estudio-confirmatorio.json)
- [Corrección antes del agarre](documentacion/correccion-preagarre.md) · [Apertura ajustada del OpenArm](documentacion/apertura-recogida.md) · [Comprobación de cámara](documentacion/comprobacion-deposito.md)
- [Aportación de las mejoras del ciclo](documentacion/resultados-ablacion.md)
- [Validación de la v0.3.1](documentacion/resultados-cierre.md) · [SO-101 tras un segundo clic](media/so101-confirmacion-deposito.mp4) · [OpenArm tras un segundo clic](media/openarm-confirmacion-deposito.mp4)
- [Comparación visual de la apertura](media/agarre-piezas-cercanas.mp4) · [Demostración de la corrección XY](media/correccion-visual.mp4)
- [Código en GitHub de David](https://github.com/david2526IA/sam2-robot-manipulation) · [Código en GitHub de Bravo Robots](https://github.com/Bravo-Robots/g10-sam2-pick-and-place-mujoco)

Los datos tabulares de G10 usan la [licencia MIT](LICENSE). Las referencias robóticas mostradas en los
renders conservan sus avisos [SO-101](licencias/Apache-2.0-SO-101.txt) y [OpenArm](licencias/Apache-2.0-OpenArm.txt).
La implementación y los pesos de SAM 2 se rigen por la licencia de [Meta](https://github.com/facebookresearch/sam2).
