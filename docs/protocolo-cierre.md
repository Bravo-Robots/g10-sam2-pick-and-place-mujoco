# Validación en MuJoCo después del ajuste de altura

En los dos fallos de la [comparación original](resultados-reservados.md), el SO-101 localizó
la pieza y la elevó. La traza de desarrollo muestra que perdió contacto durante el traslado.
El controlador con recuperación desplaza ahora la pinza en Z según la diferencia entre el lado
conocido del cubo y los 30 mm nominales. Se aplica al descenso, al cierre y a la altura de depósito
y apertura. La simulación conserva las mismas mallas, actuadores y parámetros de contacto.

La repetición de los casos originales es una prueba de regresión. Para medir el comportamiento
fuera de los casos que motivaron el ajuste, se predefinen estas condiciones adicionales:

| Condición | Lado (mm) | Tiempo (s) | Desplazamiento XY (mm) | Giro (°) | Acercamiento de la vecina (mm) |
| --- | ---: | ---: | --- | ---: | ---: |
| 28 mm, desplazamiento tardío | 28 | 0,40 | −10, 7 | 9 | 7 |
| 29 mm, desplazamiento temprano | 29 | 0,20 | 7, −5 | −10 | 5 |
| 31 mm, desplazamiento tardío | 31 | 0,40 | 10, −8 | −9 | 7 |
| 32 mm, desplazamiento temprano | 32 | 0,20 | −9, 6 | 11 | 5 |
| Oclusión con piezas distintas, 28 mm | 28 | 0,20 | 6, 3 | −7 | 4 |
| Oclusión con piezas gemelas, 32 mm | 32 | 0,20 | −5, −4 | 7 | 4 |

La oclusión de las dos últimas condiciones ocurre a los 0,30 s. Cada condición se repite
con los dos brazos y ambas piezas, en el modo original de una revisión y en el modo con recuperación
y altura ajustada. Se aplican los criterios físicos del [protocolo anterior](protocolo-reservado.md).
Se comprueban por separado el éxito autónomo en los 20 casos sin gemelos y la retirada sin
cierre en los cuatro casos ambiguos. La reanudación manual se ensaya aparte en la web.

La comprobación de cámara se valida además con cuatro reanudaciones en la interfaz (los dos
brazos por las dos piezas), casos nominales y pruebas de regresión en las que el destino contiene
una región preexistente o aparece un cambio de un solo fotograma. La métrica visual exige
una sola región estable de aspecto compatible en el destino. Se conserva el estado de SAM 2
cuando el cambio RGB permite comprobar el depósito tras una pérdida del seguimiento.

El cierre de esta versión comprende únicamente los dos brazos simulados. La altura de los cubos
es un parámetro de la escena. El ensayo no mide estimación de altura.
