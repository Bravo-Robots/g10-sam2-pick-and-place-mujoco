# Resultados de recuperación antes del agarre

Ensayo de la versión 0.3.0. La versión 0.3.1 repite estos casos con el ajuste de altura y
añade una muestra nueva. [Validación de la versión 0.3.1](resultados-cierre.md).

Se ejecutaron 56 intentos de MuJoCo con SAM 2.1 Hiera Tiny en CUDA.
Cada combinación de brazo, pieza y condición se ejecutó con una revisión única
a los 0,30 s y con el ciclo nuevo que añade una revisión a los 0,50 s.
[Protocolo](protocolo-reservado.md) · [Datos completos](evidencia/reservado/resultados.csv) ·
[Entorno](evidencia/reservado/resultados.entorno.txt).

| Condición | Revisión única | Con recuperación |
| --- | ---: | ---: |
| Nominal, 30 mm | 4/4 | 4/4 |
| Temprano, 27 mm | 4/4 | 4/4 |
| Temprano, 33 mm | 4/4 | 4/4 |
| Tardío, 27 mm | 2/4 | 2/4 |
| Tardío, 33 mm | 0/4 | 4/4 |
| Oclusión breve, piezas distintas | 0/4 | 4/4 |
| Oclusión breve, piezas gemelas | 0/4 | 0/4 |
| **Total de ciclos completos** | **14/28** | **22/28** |

- **Después de la primera revisión.** En los ocho pares con desplazamiento a los 0,40 s, el
  error XY mediano inmediatamente antes de cerrar bajó de 14,38 a 0,31 mm. El éxito
  pasó de 2/8 a 6/8. Los dos fallos restantes son del SO-101 con cubos de 27 mm.
  El brazo los elevó más de 74 mm, pero acabaron a 83,48 y 135,45 mm del destino.
- **Oclusión breve.** Con piezas de apariencia distinta se recuperaron los cuatro
  intentos y la duración simulada subió de 11,1 s en nominal a 12,2 s al aparcar y
  repetir la aproximación. Con piezas gemelas se pidió confirmación en los cuatro casos.
  Ninguno de estos cuatro intentos llegó a la fase de agarre.
- **Identidad.** En los 56 intentos no se registró contacto simultáneo de los dos
  dedos con la pieza vecina en las muestras de 0,10 s.

## Reanudación en la web

En Chrome, se probó un ejemplo por brazo con dos cubos del mismo color, un desplazamiento de
6 mm tras el primer clic y la pérdida simulada. La web mostró la escena donde se aparcó el brazo,
aceptó el segundo clic sobre la nueva posición y enlazó ambos diagnósticos. Cada brazo depositó
la pieza elegida según los contactos de MuJoCo. La comprobación de cámara devolvió
`mascara_insuficiente` al final en ambos ejemplos. Estos intentos adicionales se registran aparte
de los 56 del protocolo.

| Brazo | Pieza marcada | Elevación (mm) | Error de depósito (mm) | Vídeo |
| --- | --- | ---: | ---: | --- |
| SO-101 | Azul | 76,90 | 4,33 | [Retirada y reanudación](evidencia/reservado/so101-segundo-clic.mp4) |
| OpenArm v2 | Naranja | 79,47 | 1,46 | [Retirada y reanudación](evidencia/reservado/openarm-segundo-clic.mp4) |

[Resultados web](evidencia/reservado/reanudacion-web.json) ·
[SO-101, pausa](evidencia/reservado/so101-confirmacion.jsonl) · [SO-101, continuación](evidencia/reservado/so101-reanudacion.jsonl) ·
[OpenArm, pausa](evidencia/reservado/openarm-confirmacion.jsonl) · [OpenArm, continuación](evidencia/reservado/openarm-reanudacion.jsonl).

## Reproducir la comparación

Instala los [modelos y SAM 2.1](../diseno/README.md#entorno-y-modelos). Desde la raíz:

```bash
MUJOCO_GL=egl python -m seguimiento.ensayo_reservado salidas/reservado/resultados.csv --dispositivo cuda
```

La última revisión del primer acercamiento ocurre a los 0,50 s, antes del descenso. Las cifras
cubren una pérdida breve y los cambios de pose de este protocolo. La calibración de la altura
de la pieza y la geometría de agarre siguen siendo específicas de la celda. La verificación de
la cámara y la evaluación por contactos se registran por separado.
