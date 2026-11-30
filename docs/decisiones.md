# Decisiones

## 30/11/2026 · Claude — referencias antes que SAM 2

Se construyen primero la escena, la verdad de referencia, las métricas y tres seguidores clásicos con las bibliotecas ya instaladas. `estatico` existe para detectar condiciones demasiado fáciles.

## 30/11/2026 · Claude — OpenCV sin módulos adicionales

Se usan CamShift y Lucas–Kanade, incluidos en `opencv-python-headless`. Los seguidores CSRT o KCF exigen el paquete `contrib`, que no está instalado, y devuelven cajas, no máscaras.

## 30/11/2026 · Claude — segmentación sin antialias

Con cuatro muestras por píxel, el renderizado de segmentación mezclaba identificadores en los bordes y la máscara verdadera incluía puntos de otros objetos iguales al objetivo. El seguidor por color arrancaba con una ventana que abarcaba tres objetos y obtenía un IoU cercano a cero en tres de cuatro semillas. El contexto de segmentación se crea ahora con cero muestras. La prueba `test_mascara_sin_pixeles_ajenos` falla si se reintroduce el fallo.

## 30/11/2026 · Claude — entero nativo para el tipo de geometría

Comparar la imagen de segmentación con la enumeración de MuJoCo tardaba unos 150 ms por llamada. Con `int(...)`, las pruebas pasaron de 118 s a 7 s.

## 30/11/2026 · Claude — cambios de escena hechos mirando cifras de desarrollo

Antes de congelar el protocolo, y solo con semillas de desarrollo:

1. **Barra más ancha** (semieje de 0,022 a 0,042 m): con la anterior, el objetivo ancho quedaba visible en más de un 10 % en dos de las cuatro semillas.
2. **Desplazamiento de la vista en `oclusion` y `salida`:** la cámara volvía al encuadre inicial y repetir la primera máscara contaba como recuperación.
3. **Mesa más grande:** al apartar la vista entraba en el encuadre el borde, sobre fondo negro.
4. **Objetos iguales solo en `distractores`:** presentes siempre, `color` se iba a ellos tras cada oclusión y la recuperación medía ambigüedad en vez de reaparición.

Estos cambios hacen las condiciones más específicas y alteran las cifras de los seguidores. Después de congelar el protocolo no se admiten.

## 30/11/2026 · Claude — SAM 2.1 alimentado fotograma a fotograma

El predictor oficial carga el vídeo completo. El adaptador conserva su estado y le entrega un fotograma cada vez, con `num_frames` igual al número visto (con un suelo de 16, el máximo de punteros de memoria). Así la comparación con los clásicos es causal. `test_coincide_con_el_modo_oficial` exige un IoU mayor que 0,99 con las máscaras del modo oficial en 24 fotogramas.

Alternativa descartada: usar el modo oficial sobre el vídeo entero. Daría las mismas máscaras hacia delante, pero no serviría para operar en directo.

## 30/11/2026 · Claude — instalación en Windows nativo

Meta recomienda WSL. En Windows ha funcionado sin la extensión opcional de CUDA (`SAM2_BUILD_CUDA=0`), así que el relleno de huecos pequeños queda desactivado (`fill_hole_area = 0`). Afecta igual al modo oficial cargado por este adaptador, que es con el que se compara.

## 30/11/2026 · Claude — efecto techo

Con las seis condiciones actuales, SAM 2.1 `tiny` obtiene entre 0,982 y 0,988 de media. Antes de congelar hay que añadir dificultad, con niveles fijados sin mirar semillas confirmatorias. Candidatas: ruido de sensor y desenfoque por movimiento, objetivo pequeño, objetos iguales que se crucen e intercambien la posición, oclusión total prolongada y texturas en los objetos.

## 30/11/2026 · Claude — cinco condiciones difíciles, registradas antes de ejecutar SAM 2

Escrito el 30/11/2026 a las 14:56, **antes de ejecutar SAM 2 en ninguna de ellas**. Es un registro hecho en local y publicado junto con los resultados: el historial de Git no acredita ese orden.

| Condición | Referencia pareada | Único factor que cambia | Nivel |
| --- | --- | --- | --- |
| `degradada` | `movimiento` | Desenfoque por movimiento y ruido | 9 instantes en una exposición de un fotograma; ruido σ = 10 |
| `pequeno` | `movimiento` | Tamaño del objetivo | Escala 0,35 |
| `camuflaje` | `movimiento` | Aspecto del objetivo | Moteado con el tono de la mesa |
| `cruce` | `estable` | Un gemelo intercambia su posición con el objetivo | ±0,12 m, separados 0,09 m en profundidad |
| `oculto` | `oclusion` | Oclusión total prolongada con desplazamiento oculto | Pantalla opaca; 0,14 m |

Reglas fijadas:

- Los niveles de `[dificultad]` no se cambian según lo que obtenga SAM 2. Si una condición sigue en el techo, se informa así.
- Se ejecuta SAM 2 una vez con las semillas de desarrollo y se informan todas las condiciones.
- Cada condición comparte con su referencia la trayectoria de cámara para la misma semilla.

Antes de ese registro, la validez de las escenas se comprobó solo con las referencias clásicas, las pruebas y la inspección de imágenes. Hubo una corrección: en `oculto` el objetivo se desplazaba en el mismo sentido que la vista y reaparecía casi en el mismo píxel (IoU 0,37 entre la primera y la última máscara); ahora va en sentido contrario.

## 30/11/2026 · Claude — resultado de las condiciones difíciles (desarrollo)

Se ejecutó SAM 2.1 una vez con los niveles registrados, sin cambiarlos. `pequeno` produce una caída de 0,058; `camuflaje` 0,022; `degradada` 0,017; `cruce` ninguna, y `oculto` sale 0,013 por encima de `oclusion`. Se conservan las once condiciones tal como están: endurecerlas ahora hasta que SAM 2.1 falle sería escoger los niveles según el resultado.

## 30/11/2026 · Claude — distancia de contorno

Se añade la distancia media simétrica entre contornos, en píxeles, como métrica secundaria. Un píxel de error en el borde vale lo mismo en cualquier tamaño, mientras que el IoU castiga más al objeto pequeño; una prueba lo comprueba. Se descartó la medida F de contornos con la tolerancia habitual del 0,8 % de la diagonal: son 7 píxeles, un tercio de la anchura del objetivo en `pequeno`.

## 30/11/2026 · Claude — protocolo congelado

El usuario aprobó añadir la métrica, congelar y lanzar el estudio. Cambios respecto del borrador:

- Criterios precisos de H2 (parejas discordantes) y definición de «mejor referencia» en H1.
- Se declara H1 y H3 como replicaciones de lo visto en desarrollo.
- Veredictos calculados por el código, escrito antes de ver datos confirmatorios.
- Ejecución reanudable que se detiene si cambia un fichero congelado.

No se añade un cruce con oclusión total ni la variante `small`: serían condiciones o métodos nuevos pensados después de ver resultados, y quedan para otro estudio. Las condiciones, niveles y seguidores no cambian respecto de la evaluación de desarrollo.

## 30/11/2026 · Claude — estudio terminado

330 secuencias en una sola ejecución, de las 19:23 a las 21:11 (hora local), con el congelado intacto. H1 y H3 apoyadas; H2 no. No se ha cambiado ningún fichero congelado ni repetido ninguna secuencia. El protocolo se deja tal como se congeló, incluida su cabecera, porque forma parte de las huellas; los resultados están en [discusion.md](discusion.md).

La figura se genera con un módulo añadido después (`figuras.py`), que solo dibuja datos guardados. La inspección de las tres secuencias en que una referencia supera a SAM 2.1 es exploratoria.

## 30/11/2026 · Claude — pendiente

- Licencia de las futuras evidencias en vídeo, interfaz web y tarea con el brazo.
- Si se añade la variante `small`.
- Licencia, que decide el propietario antes de la primera publicación.
