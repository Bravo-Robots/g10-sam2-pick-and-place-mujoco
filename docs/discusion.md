# Resultados y discusión

Estudio confirmatorio del 30/11/2026: 330 secuencias simuladas (11 condiciones × 30 semillas), cuatro seguidores sobre las mismas imágenes. Todo es **simulación**. Datos: [`evidencia/confirmatorio/estudio.json`](evidencia/confirmatorio/estudio.json). Criterios: [protocolo congelado](protocolo.md).

## Orden de los hechos

El protocolo y sus huellas se fusionaron en GitHub a las 18:22 UTC ([PR #3](https://github.com/david2526IA/sam2-robot-manipulation/pull/3)); el estudio empezó a las 18:23 UTC y terminó a las 20:11 UTC, en una sola ejecución y sin interrupciones. El informe anota el commit `7ab28da` y la huella del congelado. No se excluyó ni repitió ninguna secuencia, y el análisis guardado se reproduce a partir de las secuencias.

![IoU medio por condición y seguidor](evidencia/confirmatorio/iou.png)

## Hipótesis

| Id | Veredicto | Resultado |
| --- | --- | --- |
| H1: SAM 2.1 supera a la mejor referencia en las once condiciones | **Apoyada** | Ventaja entre 0,107 (`camuflaje`) y 0,376 (`cruce`); los once intervalos quedan por encima de cero |
| H2: en `salida` y `oculto` recupera el objetivo en más secuencias que cada referencia | **No apoyada** | En `salida`, `color` recupera 29 de 30 y SAM 2.1, 28 |
| H3: alguna condición difícil lo degrada en 0,05 o más | **Apoyada**, por muy poco | Solo `pequeno`: 0,052 (0,049 a 0,055) |

H1 y H3 eran replicaciones de lo visto en desarrollo, y así se declaró antes de medir.

### H1

SAM 2.1 `tiny` obtiene entre 0,934 y 0,994 de IoU medio con ausencias. En 327 de las 330 secuencias ninguna referencia lo iguala o supera; en las 3 restantes alguna puntúa más.

### H2

| Condición | `sam2` | `color` | `flujo` | `estatico` | Parejas discordantes con `color` | p (McNemar) |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| `salida` | 28 | 29 | 0 | 0 | 0 solo SAM 2.1, 1 solo `color` | 1,00 |
| `oculto` | 30 | 27 | 0 | 0 | 3 solo SAM 2.1, 0 solo `color` | 0,25 |

La hipótesis exigía ganar en las dos condiciones. Ni siquiera la diferencia en `oculto` es distinguible del azar con estas 30 secuencias. En ambas condiciones no hay objetos iguales al objetivo, así que el color basta casi siempre para reencontrarlo; el resultado no dice qué pasaría con gemelos en escena.

### H3

| Condición difícil | Referencia | Caída de IoU con ausencias | Intervalo 95 % |
| --- | --- | ---: | --- |
| `pequeno` | `movimiento` | 0,052 | 0,049 a 0,055 |
| `camuflaje` | `movimiento` | 0,032 | 0,027 a 0,037 |
| `degradada` | `movimiento` | 0,013 | 0,012 a 0,014 |
| `cruce` | `estable` | −0,001 | −0,001 a 0,000 |
| `oculto` | `oclusion` | −0,013 | −0,015 a −0,011 |

El criterio preregistrado pedía una media de 0,05 o más con el intervalo por encima de cero, y `pequeno` lo cumple. El intervalo incluye valores por debajo de 0,05: **el apoyo es marginal** y no conviene leerlo como una degradación grande. `camuflaje` y `degradada` bajan a SAM 2.1 de forma clara pero pequeña.

## Análisis secundario: objeto pequeño

La distancia de contorno de SAM 2.1 pasa de 0,20 píxeles en `movimiento` a 0,34 en `pequeno`: 0,14 más (0,12 a 0,16). Según lo previsto en el protocolo, el contorno también empeora, así que la caída del IoU no se explica solo porque un objeto pequeño castigue más cada píxel. El error sigue por debajo de un píxel, y este análisis no separa cuánto de la caída se debe a cada causa.

## Dónde falla SAM 2.1 (exploratorio)

Se miraron después del estudio las tres secuencias en las que una referencia lo supera. No estaba previsto y son solo tres casos.

| Condición y semilla | IoU de SAM 2.1 | Lo que se ve |
| --- | ---: | --- |
| `salida`, 21000002 | 0,565 | Al volver la vista, marca otra taza de un verde más oscuro |
| `salida`, 21000020 | 0,626 | Al volver, marca otra taza de color parecido |
| `distractores`, 21000003 | 0,766 | Tras el cruce, la máscara incluye también a un gemelo |

En los tres casos el error va a un objeto de la misma forma y color igual o parecido. Estudiarlo pide una condición nueva, con salida del encuadre y gemelos, registrada antes de medir.

Los mosaicos se regeneran llamando a `seguimiento.media.grabar` con esas semillas; la orden `grabar` solo admite semillas de desarrollo.

## Coste

- Memoria máxima reservada por PyTorch: **663 MiB**.
- Latencia mediana por condición: entre 111 y 117 ms por fotograma en una RTX 5070 Laptop, con la GPU libre al empezar y el mismo proceso renderizando las escenas; el portátil hacía además otras tareas ligeras. Es un dato descriptivo y no entra en ninguna conclusión.

## Qué no permiten afirmar estos resultados

- Nada sobre imágenes reales: escenas sintéticas, colores planos y sin desenfoque salvo en `degradada`.
- Las referencias son métodos clásicos sencillos. Ganarles no sitúa a SAM 2.1 frente a otros seguidores aprendidos.
- Solo se ha probado la variante `tiny`, con una máscara inicial perfecta.
- Cada dificultad tiene una sola intensidad; no hay curvas de degradación.
- En `cruce` un objeto tapa al otro solo en parte.
- No se ha medido el éxito de una tarea de manipulación.
