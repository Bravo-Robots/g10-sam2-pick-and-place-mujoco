# Comprobación de depósito en la cámara cenital

En el modo con recuperación de la versión 0.3.1, la demo guarda una imagen de B antes
del ciclo y compara las dos últimas vistas del brazo aparcado. Si aparece una sola región
estable de tamaño y tono compatibles con la pieza, confirma el depósito visual. La máscara
de SAM 2 acredita la confirmación si se solapa con la región. Si pierde la máscara,
el diagnóstico conserva el estado del seguidor y registra la comprobación mediante el
cambio RGB. El modo de una sola revisión conserva el criterio de máscara descrito abajo.
[Resultados de la versión 0.3.1](resultados-cierre.md).

## Pruebas iniciales con la máscara seguida

Al aparcar el brazo, la demo proyecta la máscara final del seguidor a la bancada. Si su área es aceptable
respecto a la selección inicial y su centro cae a un máximo de 12 mm del centro de B, muestra «Máscara en la
zona de depósito». Una máscara pequeña, mezclada o vacía requiere revisar el vídeo. Una máscara válida
fuera de B produce un estado propio. El criterio comprueba posición visual; el diagnóstico físico se
calcula por separado con contacto, elevación, apoyo, liberación y desplazamiento de la pieza vecina en MuJoCo.

| Caso | Éxito físico | Estado de cámara |
| --- | --- | --- |
| SO-101 azul con consigna inicial y −18 mm en X | No | Máscara fuera de destino |
| SO-101 azul con corrección y −18 mm en X | Sí | Máscara confirmada en B |
| SO-101 naranja nominal con consigna inicial | Sí | Máscara insuficiente |
| OpenArm naranja con corrección y −18 mm en Y | Sí | Máscara confirmada en B |

La comprobación se ensayó en cuatro casos ilustrativos. La identidad puede perderse durante oclusiones
y la proyección supone una pieza apoyada de altura conocida. [CSV de los cuatro casos](evidencia/publicacion/datos/verificacion_visual.csv)
