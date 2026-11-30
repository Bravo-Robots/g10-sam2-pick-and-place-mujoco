# Protocolo del estudio

**Estado: congelado el 30/11/2026**, antes de generar ninguna secuencia con semillas confirmatorias. Las huellas del protocolo, la configuración y el código están en [`congelado.json`](congelado.json); la orden `estudio` se niega a ejecutarse si alguna cambia. Se publica en GitHub antes de lanzar el estudio, de modo que el historial acredita este orden.

## Pregunta

> Si el objeto objetivo se señala una sola vez, ¿cuánto tiempo conserva su máscara un seguidor mientras la cámara se mueve, el objeto se tapa o sale del encuadre, aparecen objetos iguales o cambia la luz? ¿Qué gana SAM 2.1 frente a métodos clásicos y cuánto cuesta en latencia y memoria?

## Conocimiento previo

Antes de congelar se evaluaron cuatro semillas de desarrollo en las once condiciones ([datos](evidencia/desarrollo/evaluacion.json)):

- SAM 2.1 superaba al mejor de los otros seguidores en las once condiciones. **H1 es por tanto una replicación**, no una predicción a ciegas.
- En `salida`, `color` recuperaba el objetivo tantas veces como SAM 2.1; en `oculto`, una menos. H2 puede no apoyarse.
- Solo `pequeno` hacía caer a SAM 2.1 en 0,05 o más (0,058). **H3 también es una replicación.**
- La distancia de contorno, añadida después, **no se calculó** en esas semillas.

Las escenas se ajustaron mirando cifras de desarrollo; los niveles de las condiciones difíciles se fijaron en local antes de ejecutar SAM 2.1 en ellas ([decisiones](decisiones.md)). Antes de congelar se comprobó, con las semillas 92 000 000 a 92 000 039 (ajenas al estudio), que el objetivo se ve en el primer fotograma de las once condiciones, y con seis de ellas, que los seguidores clásicos recorren todas las secuencias sin errores.

## Condiciones

| Condición | Qué ocurre |
| --- | --- |
| `estable` | La cámara oscila despacio alrededor de la mesa |
| `movimiento` | La cámara gira y se acerca con rapidez |
| `oclusion` | Una barra, sustituto de una pinza, pasa entre la cámara y el objetivo; mientras, la vista se desplaza |
| `salida` | La cámara aparta la vista hasta perder el objetivo y vuelve a un encuadre distinto del inicial |
| `distractores` | Dos objetos de igual forma y color pasan junto al objetivo |
| `luz` | La intensidad de la iluminación cae y se recupera |

### Condiciones difíciles

Cada una cambia un solo factor respecto de su referencia y usa, con la misma semilla, la misma trayectoria de cámara. Los niveles están en la sección `dificultad` de la configuración.

| Condición | Referencia | Qué ocurre |
| --- | --- | --- |
| `degradada` | `movimiento` | Desenfoque por movimiento (media de la exposición) y ruido. La verdad es la máscara del instante central |
| `pequeno` | `movimiento` | El objetivo mide el 35 % |
| `camuflaje` | `movimiento` | El objetivo pierde su color y toma un moteado como el de la mesa |
| `cruce` | `estable` | Un objeto igual intercambia su posición con el objetivo, pasando por delante o por detrás según la semilla |
| `oculto` | `oclusion` | Una pantalla lo tapa por completo mientras se desplaza |

Los objetos iguales solo aparecen en `distractores` y `cruce`. En todas las condiciones hay objetos de colores y formas sorteados alrededor.

## Diseño

- **Secuencias:** 30 semillas confirmatorias (desde 21 000 000) en cada una de las 11 condiciones: 330 secuencias de 120 fotogramas.
- Cada secuencia queda determinada por la pareja (semilla, condición). La semilla cambia la forma y el color del objetivo, la disposición de la mesa, su textura y las fases del movimiento.
- **Una sola ejecución.** Si se interrumpe, se reanuda desde la última secuencia terminada con el mismo congelado.
- **Exclusiones:** ninguna. Un error detiene el estudio; no se descarta ni se sustituye ninguna secuencia.
- Si hubiera que cambiar un fichero congelado, se anota la razón en `decisiones.md`, se vuelve a congelar y se repite el estudio entero. Los resultados anteriores se conservan e informan.

## Seguidores

| Nombre | Idea | Papel |
| --- | --- | --- |
| `estatico` | Devuelve siempre la máscara inicial | Suelo: cuánto se acierta sin seguir nada |
| `color` | Histograma de tono y saturación con CamShift | Referencia clásica de apariencia |
| `flujo` | Flujo óptico de Lucas–Kanade y transformación de semejanza | Referencia clásica de movimiento |
| `sam2` | SAM 2.1 `tiny` con la misma máscara inicial, un fotograma cada vez | Método estudiado |

Todos reciben la misma máscara verdadera del primer fotograma y, después, solo imágenes en color, en orden. Ninguno ve fotogramas futuros. Los tres primeros son las **referencias** de las hipótesis.

## Verdad de referencia

La máscara verdadera sale del renderizado de segmentación de MuJoCo: son los píxeles visibles del objetivo.

## Métricas

El primer fotograma, usado para iniciar, no se puntúa. «Visible» significa área verdadera ≥ `area_minima`.

| Métrica | Definición |
| --- | --- |
| **IoU con ausencias** (principal) | Media sobre todos los fotogramas; en los visibles vale el IoU y en los ausentes, 1 si el seguidor no marca objetivo y 0 si lo marca |
| IoU visible | IoU medio en los fotogramas visibles |
| Tasa de pérdida | Fracción de fotogramas visibles con IoU < `iou_perdida` |
| Falsa presencia | Fracción de fotogramas ausentes en los que el seguidor marca un área ≥ `area_minima` |
| Recuperación | Fracción de ausencias seguidas de IoU ≥ `iou_recuperado` antes de la siguiente ausencia o del final. Las ausencias que duran hasta el final no cuentan |
| Fotogramas hasta recuperar | Mediana, solo entre las ausencias recuperadas |
| Distancia de contorno | Distancia media simétrica, en píxeles, entre el contorno estimado y el verdadero. Por secuencia, la mediana de los fotogramas visibles en los que el seguidor marca algo |
| Latencia | Mediana y percentil 95 de `actualizar`, en milisegundos |

## Hipótesis

Las comparaciones son pareadas por semilla. Los intervalos son bootstrap percentil sobre secuencias, al nivel de `confianza` (95 %). Los veredictos los calcula `evaluacion.veredictos`.

| Id | Hipótesis | Se apoya si |
| --- | --- | --- |
| H1 | SAM 2.1 supera a la mejor referencia en cada una de las once condiciones | En las once, el intervalo de la diferencia de IoU con ausencias queda por encima de cero. La mejor referencia es la de mayor media en esa condición, elegida con los mismos datos, lo que juega a su favor. Al exigirse las once a la vez no se corrige por comparaciones múltiples |
| H2 | En `salida` y `oculto`, SAM 2.1 recupera el objetivo en más secuencias que cada referencia | En las dos condiciones y frente a las tres referencias, las secuencias que solo recupera SAM 2.1 superan a las que solo recupera la referencia. Una secuencia cuenta como recuperada si recupera todas sus ausencias; las que no tienen ocasión se excluyen del recuento. Se informa el valor p exacto de McNemar, sin usarlo como criterio |
| H3 | Al menos una condición difícil degrada a SAM 2.1 | Alguna tiene una caída media de IoU con ausencias de 0,05 o más frente a su referencia, con el intervalo por encima de cero. Se informan las cinco |

### Análisis secundario, sin hipótesis

- **¿Es la caída de `pequeno` un efecto de la métrica?** Diferencia pareada de la distancia de contorno de SAM 2.1, `pequeno` menos `movimiento`. Si no es mayor en `pequeno`, el error en píxeles no crece y la caída del IoU se explica por el tamaño; si es mayor, el contorno también empeora.
- Memoria máxima reservada por PyTorch y latencia de SAM 2.1, con la carga de la GPU anotada. La latencia depende de lo que esté haciendo el equipo y no se usa en ninguna conclusión.

## Límites previstos

- Imágenes sintéticas de MuJoCo: el desenfoque y el ruido de `degradada` son aproximaciones, y los materiales no son reales.
- Con una sola intensidad por condición difícil no se obtienen curvas de degradación.
- `cruce` solo produce oclusión parcial entre los dos objetos.
- La máscara inicial es la verdadera: no se mide la sensibilidad al error de quien señala.
- Los objetos se mueven cinemáticamente; no hay física de contacto ni robot.
- La métrica de tarea de la ficha (éxito de manipulación) necesita el brazo y queda para una etapa posterior.
