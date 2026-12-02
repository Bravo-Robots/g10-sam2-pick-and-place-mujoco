# Protocolo reservado de recuperación visual

La unidad de comparación es la combinación de robot, pieza y condición. Se ejecuta dos veces
desde el mismo estado inicial, con SAM 2.1 Hiera Tiny en ambos casos. El ciclo de referencia
de la versión 0.2 hace una revisión visual a los 0,30 s. El ciclo nuevo añade una revisión a
los 0,50 s y permite aparcar y volver a observar cuando falla una revisión. La reanudación
automática también repite las dos revisiones. Ambos modos comparten
la apertura de recogida ajustada. Los ensayos anteriores de cubos de 30 mm tienen su propio
[protocolo y datos](apertura-recogida.md).

| Condición | Lado (mm) | Tiempo (s) | Desplazamiento XY (mm) | Giro (°) | Acercamiento de la vecina (mm) |
| --- | ---: | ---: | --- | ---: | ---: |
| Nominal reservado | 30 | — | 0, 0 | 0 | 0 |
| Cubo pequeño, temprano | 27 | 0,20 | 8, −4 | 8 | 6 |
| Cubo grande, temprano | 33 | 0,20 | −8, 4 | −8 | 6 |
| Cubo pequeño, tardío | 27 | 0,40 | −14, −4 | −12 | 8 |
| Cubo grande, tardío | 33 | 0,40 | 14, 4 | 12 | 8 |
| Oclusión breve, aspecto distinto | 30 | 0,30 | 0, 0 | 0 | 0 |
| Oclusión breve, aspecto igual | 30 | 0,30 | 0, 0 | 0 | 0 |

El acercamiento se aplica a la vecina hacia la posición nominal de la pieza seleccionada antes
de iniciar el movimiento, con el brazo aparcado. El desplazamiento y el giro de la seleccionada
se aplican durante el acercamiento. La oclusión tapa por completo la zona de recogida solo
en la imagen de revisión. La cámara conoce la altura del cubo de cada condición para
proyectar su centro. Los puntos iniciales corresponden a las dos piezas nominales.

Se cruzan las siete condiciones con SO-101 y OpenArm y con las piezas azul y naranja,
para 28 pares y 56 intentos. El criterio principal de manipulación exige contacto de ambos dedos
con la pieza seleccionada, elevación de al menos 25 mm, apoyo y liberación al final,
depósito a no más de 12 mm del centro y desplazamiento de la vecina de hasta 2 mm. Las
máscaras y contactos de MuJoCo sirven para evaluar y preparar las perturbaciones.
Se mide también el contacto de ambos dedos con la pieza equivocada, la entrada en fase de
agarre, la duración simulada, el error XY de la consigna inmediatamente antes del agarre y la decisión
ante pérdida de visión. En la condición de aspecto igual, se considera correcta la solicitud
de un segundo clic con el brazo aparcado y la pinza abierta. Un ciclo suspendido cuenta como
manipulación incompleta. La reanudación manual se verifica aparte.

Las comparaciones son descriptivas para estas condiciones. El conjunto prueba cambios de
tamaño, giro y separación conjuntamente y no estima el efecto aislado de cada variable.
