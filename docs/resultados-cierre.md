# Validación final de G10 v0.3.1 en MuJoCo

SAM 2.1 Hiera Tiny se ejecutó en CUDA con los dos modelos de brazo, las mismas mallas y los
criterios físicos de contacto, elevación, apoyo, liberación y desplazamiento de la pieza
vecina. Se hicieron 104 intentos, 52 por modo.
[Protocolo](protocolo-cierre.md) · [Regresión](evidencia/cierre/regresion.csv) ·
[Casos nuevos](evidencia/cierre/nuevos.csv).

| Muestra | Revisión única | Con recuperación y altura ajustada | Pausas por gemelos en el modo nuevo |
| --- | ---: | ---: | ---: |
| 28 condiciones de regresión | 14/28 | **24/28** | 4/4 |
| 24 condiciones nuevas | 11/24 | **20/24** | 4/4 |
| Total | 25/52 | **44/52** | **8/8** |

El modo nuevo completó los 44 casos que admitían depósito autónomo. Los ocho restantes
pidieron un segundo clic y terminaron sin entrar en la fase de agarre. En el conjunto de
104 intentos no se registró contacto simultáneo de los dos dedos con la pieza vecina en
las muestras de 0,10 s.

Los dos depósitos fallidos del SO-101 con cubos de 27 mm bajaron de 83,48 y 135,45 mm
de error en la versión anterior a 5,60 y 5,63 mm. Los otros casos de la comparación
original conservaron su resultado de éxito, fallo o pausa.
[Comparación anterior](resultados-reservados.md).

## Comprobación en la interfaz

La cámara confirmó el depósito en las cuatro reanudaciones con piezas gemelas, tras
solicitar un segundo clic con la pinza abierta. En los cuatro casos, SAM 2 perdió la
máscara durante la manipulación. La comprobación usó la aparición de una región de
color compatible en B, comparada con la imagen anterior al ciclo y estable durante
dos fotogramas. El diagnóstico conserva el estado de SAM 2 y el método de confirmación.
También se verificó un desplazamiento de 12 mm después de la primera revisión con
cada brazo. [Datos de las cuatro reanudaciones](evidencia/cierre/reanudaciones-web.json).

- [SO-101, vídeo](evidencia/cierre/so101-confirmacion-deposito.mp4) · [Pausa](evidencia/cierre/so101-azul-pausa.jsonl) · [Confirmación](evidencia/cierre/so101-azul-confirmado.jsonl).
- [OpenArm v2, vídeo](evidencia/cierre/openarm-confirmacion-deposito.mp4) · [Pausa](evidencia/cierre/openarm-naranja-pausa.jsonl) · [Confirmación](evidencia/cierre/openarm-naranja-confirmado.jsonl).

## Reproducción

```bash
MUJOCO_GL=egl python -m seguimiento.ensayo_reservado salidas/cierre/regresion.csv --serie regresion
MUJOCO_GL=egl python -m seguimiento.ensayo_reservado salidas/cierre/nuevos.csv --serie nuevos
```

[Entorno de regresión](evidencia/cierre/regresion.entorno.txt) ·
[Entorno de los casos nuevos](evidencia/cierre/nuevos.entorno.txt).
La validación cubre cubos de 27 a 33 mm con altura conocida, los giros y desplazamientos
del protocolo y una cámara fija. La comprobación visual mide una aparición compatible
en B. En escenas con más objetos iguales o cambios externos en B, la identidad requiere
evidencia adicional.
