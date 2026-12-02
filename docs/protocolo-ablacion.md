# Aportación de las mejoras del ciclo

La comparación de [v0.3.1](resultados-cierre.md) cambia la visión y la altura a la vez.
Aquí se repiten sus 52 condiciones (28 de regresión y 24 adicionales) con cuatro variantes
para medir qué aporta cada bloque al incorporarlo. Cada variante comparte el mismo
modelo SAM 2.1, los puntos iniciales, la secuencia de perturbación y los criterios
físicos de la comparación anterior.

| Variante | Política visual | Altura |
| --- | --- | --- |
| Revisión única | Observación a los 0,30 s | Fija |
| Segunda revisión | Observaciones a los 0,30 y 0,50 s, comprobación de tono, detención ante pérdida | Fija |
| Recuperación | Segunda revisión, retirada y recuperación automática o con segundo clic | Fija |
| Completo | Segunda revisión y recuperación | Adaptada al tamaño conocido |

La unidad de comparación es la combinación de robot, pieza y condición. El resultado
principal es el depósito completo según contactos de MuJoCo. La detención ante piezas
gemelas se registra aparte y no cuenta como depósito. Se cruzan los resultados por
tipo de incidente para interpretar cada diferencia. La comprobación de depósito por RGB
solo informa del resultado visual y queda fuera de esta comparación de control.

Los casos se reutilizan para aislar cambios del código. Los conteos de esta prueba
describen ese banco de MuJoCo; cada diferencia depende del orden de incorporación.
