# Qué aporta cada mejora del ciclo

Se repitieron 52 condiciones pareadas con cuatro variantes y los dos brazos en MuJoCo.
El criterio de éxito exige agarre con ambos dedos, elevación, apoyo y liberación, error
de depósito de hasta 12 mm y movimiento de la pieza vecina de hasta 2 mm.
[Protocolo](protocolo-ablacion.md) · [208 ciclos](evidencia/ablacion/ciclos.csv) · [Entorno](evidencia/ablacion/ciclos.entorno.txt).

| Variante | Depósitos completos | Ganados frente a la fila anterior | Perdidos frente a la fila anterior |
| --- | ---: | ---: | ---: |
| Una revisión a los 0,30 s | 25/52 | — | — |
| Segunda revisión y validación de tono | 30/52 | 6 | 1 |
| Segunda revisión, tono y recuperación | 36/52 | 6 | 0 |
| Ciclo completo, con ajuste de altura | **44/52** | **8** | **0** |

- La segunda revisión recuperó seis depósitos con desplazamientos tardíos. Un caso
  tardío del SO-101 con cubo de 28 mm dejó de cumplir el criterio de depósito a altura fija.
- La recuperación volvió a localizar la pieza en las ocho oclusiones con colores distintos.
  Seis acabaron en depósito a altura fija. Ante ocho oclusiones con gemelos, el brazo se retiró,
  mantuvo la pinza abierta y pidió confirmación.
- Ajustar la altura completó ocho depósitos adicionales del SO-101 con cubos de 27 a 29 mm,
  incluidos dos que ya habían recuperado la visión tras una oclusión.

Los 44 casos que admitían depósito automático se completaron con el ciclo completo.
En las 208 trazas no se observó contacto simultáneo de los dos dedos con la pieza vecina
en las muestras de 0,10 s. Las variantes son acumulativas y las conclusiones se limitan
a estas condiciones de simulación. La prueba reutiliza casos ya conocidos.
[Validación anterior, incluidos los vídeos de reanudación](resultados-cierre.md).

## Reproducir

```bash
MUJOCO_GL=egl python -m seguimiento.ensayo_reservado salidas/ablacion/ciclos.csv --serie ablacion
```
