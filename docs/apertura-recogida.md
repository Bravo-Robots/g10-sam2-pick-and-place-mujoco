# Apertura de recogida del OpenArm v2

En los dos fallos del ensayo de corrección XY, los pads del OpenArm tocaron la pieza vecina durante el
descenso, antes del cierre. Ambos objetivos llegaron al destino. Se probó una apertura menor para
reducir el espacio que barren los dedos junto a la pieza.

Con la corrección activa, el OpenArm usa una consigna de **−0,17 rad por dedo** en la aproximación y
el descenso tras la revisión visual. La apertura completa de **−0,25 rad** se usa al depositar.
La pinza del SO-101 usa sus parámetros propios. El cambio está calibrado para los cubos de 30 mm del banco.

## Comparación en MuJoCo

Se ejecutaron tres variantes por cada una de 84 condiciones (252 ciclos). La primera usa la posición
del clic inicial. La segunda actualiza XY y usa la apertura original. La tercera actualiza XY y, en
el OpenArm, estrecha la apertura de recogida. Se conservaron las 52 condiciones axiales de la prueba
previa, incluidos cuatro controles sin movimiento. La serie de validación añade 32 desplazamientos
diagonales, ±5/±15 mm y ±9/±11 mm, en ambos brazos y colores. Las posiciones exactas del simulador
permiten aplicar la perturbación y puntuar el ciclo.

| Brazo | Casos con movimiento | Posición del clic | Corrección XY | Corrección XY + apertura reducida |
| --- | ---: | ---: | ---: | ---: |
| SO-101 | 40 | 9/40 | 40/40 | 40/40 |
| OpenArm v2 | 40 | 36/40 | 36/40 | 40/40 |
| **Total** | **80** | **45/80** | **76/80** | **80/80** |

En los controles sin desplazamiento, los tres modos lograron 4/4. Los 104 resultados de la
primera comparación se reprodujeron en éxito, elevación, error de depósito, desplazamiento de la
vecina y contacto con ambos dedos. Los cuatro fallos de la corrección XY en el OpenArm fueron
incumplimientos del límite de 2 mm de desplazamiento de la pieza vecina.

| Caso de OpenArm | Antes del ajuste | Tras el ajuste |
| --- | ---: | ---: |
| Cubo azul, +18 mm en Y | 8,67 mm | **0,12 mm** |
| Cubo naranja, −18 mm en Y | 23,94 mm | **0,12 mm** |

La tabla mide el máximo desplazamiento de la pieza vecina. En el ensayo completo, la corrección
con apertura reducida dejó el máximo observado en 0,12 mm. Las cifras corresponden a la bancada
simulada y las poses ensayadas.

[CSV con los 252 ciclos](evidencia/correccion/apertura-reducida.csv)

```bash
MUJOCO_GL=egl .venv/bin/python -m seguimiento.ensayo_correccion \
  salidas/correccion/apertura-reducida.csv --dispositivo cuda --diagonales
```
