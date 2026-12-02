# Comprobación de depósito en la cámara cenital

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
