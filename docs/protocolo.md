# Protocolo del estudio

**Estado: borrador del 30/11/2026.** Todavía no se ha generado ninguna secuencia con semillas confirmatorias. El texto y [`config/estudio.toml`](../config/estudio.toml) se congelan antes de hacerlo. SAM 2.1 ya está integrado. Como en desarrollo rozaba el máximo en las seis condiciones básicas, se añadieron cinco difíciles, con niveles registrados antes de ejecutarlo en ellas. Hasta entonces las hipótesis pueden cambiar, y cada cambio se anota en [decisiones.md](decisiones.md).

## Pregunta

> Si el objeto objetivo se señala una sola vez, ¿cuánto tiempo conserva su máscara un seguidor mientras la cámara se mueve, el objeto se tapa o sale del encuadre, aparecen objetos iguales o cambia la luz? ¿Qué gana SAM 2.1 frente a métodos clásicos y cuánto cuesta en latencia y memoria?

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

Cada secuencia queda determinada por la pareja (semilla, condición). La semilla cambia la forma y el color del objetivo, la disposición de la mesa, su textura y las fases del movimiento.

## Seguidores

| Nombre | Idea | Papel |
| --- | --- | --- |
| `estatico` | Devuelve siempre la máscara inicial | Suelo: cuánto se acierta sin seguir nada |
| `color` | Histograma de tono y saturación con CamShift | Referencia clásica de apariencia |
| `flujo` | Flujo óptico de Lucas–Kanade y transformación de semejanza | Referencia clásica de movimiento |
| `sam2` | SAM 2.1 `tiny` con la misma máscara inicial, un fotograma cada vez | Método estudiado |

Todos reciben la misma máscara verdadera del primer fotograma y, después, solo imágenes en color, en orden. Ninguno ve fotogramas futuros.

## Verdad de referencia

La máscara verdadera sale del renderizado de segmentación de MuJoCo: son los píxeles visibles del objetivo. La fracción visible es esa área dividida por la que tendría sin la barra y sin los demás objetos.

## Métricas

El primer fotograma, usado para iniciar, no se puntúa.

| Métrica | Definición |
| --- | --- |
| IoU visible | IoU medio en los fotogramas con área visible ≥ `area_minima` |
| Tasa de pérdida | Fracción de fotogramas visibles con IoU < `iou_perdida` |
| Falsa presencia | Fracción de fotogramas ausentes en los que el seguidor marca un área ≥ `area_minima` |
| Recuperación | Fracción de ausencias seguidas de IoU ≥ `iou_recuperado` antes de la siguiente ausencia o del final |
| Fotogramas hasta recuperar | Mediana, solo entre las ausencias recuperadas |
| IoU con ausencias | Media sobre todos los fotogramas; en los ausentes vale 1 si el seguidor no marca objetivo y 0 si lo marca |
| Latencia | Mediana y percentil 95 de `actualizar`, en milisegundos, con el equipo anotado |

## Análisis

- **Unidad:** la secuencia. Las comparaciones son pareadas, porque todos los seguidores ven las mismas imágenes.
- **Intervalos:** remuestreo de secuencias (bootstrap percentil) al nivel de `confianza`.
- **Exclusiones:** ninguna. Una excepción de un seguidor detiene la evaluación; no se descarta la secuencia.
- Las condiciones sin ningún fotograma ausente informan la falsa presencia y la recuperación como «no aplica».

## Hipótesis propuestas

Redactadas el 30/11/2026. H1 y H2, después de ver cifras de desarrollo en las condiciones básicas; H3, a las 14:57, con la evaluación recién lanzada y antes de ver ningún resultado de SAM 2 en las difíciles. Se fijan al congelar el protocolo, sin haber visto semillas confirmatorias.

| Id | Hipótesis | Criterio |
| --- | --- | --- |
| H1 | SAM 2.1 supera al mejor método clásico en cada una de las once condiciones | Diferencia pareada de IoU con ausencias, con intervalo por encima de cero |
| H2 | En `salida` y `oculto`, SAM 2.1 recupera el objetivo en más secuencias que cada clásico | Recuentos pareados |
| H3 | Al menos una condición difícil degrada a SAM 2.1 (en desarrollo, solo `pequeno` llega al criterio) | Caída pareada de IoU con ausencias de 0,05 o más frente a su referencia, con intervalo que excluya el cero |

Dato descriptivo, sin hipótesis: memoria máxima y latencia de SAM 2.1 `tiny` en 8 GB.

## Límites previstos

- Imágenes sintéticas de MuJoCo: el desenfoque y el ruido de `degradada` son aproximaciones, y los materiales no son reales.
- Con una sola intensidad por condición difícil no se obtienen curvas de degradación.
- Los objetos se mueven cinemáticamente; no hay física de contacto.
- La métrica de tarea de la ficha (éxito de manipulación) necesita el brazo y queda para una etapa posterior.
