# Corrección visual antes del agarre

El primer clic inicializa SAM 2.1 y fija la primera consigna XY. Con la corrección activa, el brazo empieza
a acercarse con la pinza abierta. A los 0,30 s, una segunda imagen cenital actualiza la máscara antes
del descenso. El centro de esa máscara se proyecta en el plano calibrado de la cara superior del cubo.
Se comprueban tamaño de la máscara, zona de recogida y distancia al clic. Un cambio de menos de 1 mm
conserva la consigna. Una observación insuficiente detiene la aproximación antes de cerrar.

## Comparación pareada en MuJoCo

Se ejecutaron 104 ciclos, en 52 pares. Cada par comparte brazo, cubo, clic, pose y desplazamiento.
La intervención traslada el cubo en el tablero a los 0,20 s simulados, durante la aproximación,
sin cambiar su altura ni su orientación. Para cada uno de los dos cubos se ensayaron desplazamientos de
6, 12 y 18 mm en +X, −X, +Y y −Y, y un caso sin desplazamiento como control. El ciclo actual conserva
la consigna del clic. El corregido usa una segunda observación RGB. La posición exacta del simulador
se usa para aplicar la intervención y medir el error; la corrección usa la máscara estimada.

| Brazo | Desplazamiento | Ciclo actual | Con corrección |
| --- | ---: | ---: | ---: |
| SO-101 | 0 mm | 2/2 | 2/2 |
| SO-101 | 6 mm | 5/8 | 8/8 |
| SO-101 | 12 mm | 2/8 | 8/8 |
| SO-101 | 18 mm | 2/8 | 8/8 |
| OpenArm v2 | 0 mm | 2/2 | 2/2 |
| OpenArm v2 | 6 mm | 8/8 | 8/8 |
| OpenArm v2 | 12 mm | 8/8 | 8/8 |
| OpenArm v2 | 18 mm | 4/8 | 6/8 |
| **Total con desplazamiento** | **6 a 18 mm** | **29/48** | **46/48** |

El éxito usa el mismo criterio compuesto de G10. La pieza debe tocar ambos dedos, elevarse ≥25 mm,
acabar apoyada y libre a ≤12 mm del destino y la pieza vecina se debe mover ≤2 mm. Al activar la corrección
se recuperaron 19 ciclos, 27 tuvieron éxito con ambos modos y dos dejaron de cumplir el criterio.
El error mediano entre la consigna XY y el centro del cubo en el momento de revisión pasó de **12,00 mm a
0,70 mm** en los casos perturbados. La segunda observación tardó una mediana de 78 ms en la RTX 4090 Laptop
durante esta ejecución, incluido el render cenital. El tiempo de movimiento simulado fue 11,1 s por ciclo.

Los dos fallos corregidos ocurrieron con OpenArm al mover la pieza elegida 18 mm en Y hacia la otra.
Ambos cubos objetivo se depositaron a menos de 1 mm del centro. La pinza movió la pieza vecina **8,67 mm**
en un caso y **23,94 mm** en el otro. La corrección actualiza XY y usa la geometría de agarre original.
La prueba cubre movimientos anteriores a la segunda observación.

[CSV con los 104 ciclos](evidencia/correccion/resultados.csv)

La revisión posterior compara también una apertura menor del OpenArm en el descenso.
[Validación de la apertura reducida](apertura-recogida.md)

## Repetir la prueba

En la demo elige el brazo, el control del agarre y el movimiento de prueba. Marca el cubo y ejecuta el ciclo.
Para grabar el mismo ejemplo en ambos modos deja el desplazamiento en −18 mm de X y usa el cubo azul.

```bash
MUJOCO_GL=egl .venv/bin/python -m seguimiento.ensayo_correccion salidas/correccion/resultados.csv --dispositivo cuda
MUJOCO_GL=egl .venv/bin/python -m seguimiento.web --robot so101 --grabar 335 231 \
  --desplazar-mm -18 0 --corregir --salida salidas/correccion/ejemplo
```

La primera orden admite `--dispositivo cpu`. En su CSV, las filas `actual` y `corregido_xy` corresponden a esta comparación original. En la segunda orden, omite `--corregir` para probar la posición del clic.
