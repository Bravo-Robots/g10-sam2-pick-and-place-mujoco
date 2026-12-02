# Pruebas adversas de contacto

Barrido complementario decidido al terminar el factorial local de 108 ensayos. Este bloque exploratorio
incluye controles negativos y perturbaciones mayores que las del factorial. Se conserva un resultado
por robot y color para cada uno de los seis tratamientos (24 ciclos u órdenes). Se usa el montaje,
la métrica de tarea y la pose nominal del protocolo de célula, salvo el factor indicado.

| Tratamiento | Perturbación |
| --- | --- |
| Pinza abierta | El actuador de la pinza se limita a su postura abierta durante la serie. |
| Fricción mínima | Componente de deslizamiento de las superficies de agarre y del objetivo = 0,06. |
| Giro amplio | 35° de giro inicial del cubo en planta. |
| Giro y poca fricción | 25° en planta y fricción deslizante = 0,18. |
| Sesgo XY | Consigna de recogida desplazada +12 mm en X. |
| Fuera de alcance | Consigna desplazada +400 mm en X. |

Se espera que el ciclo sin cierre no cumpla el criterio de contacto y que el planificador rechace la
consigna a 400 mm. Los otros tratamientos delimitan el comportamiento de estas dos celdas simuladas.
El porcentaje de aprobados se informa por tratamiento, sin extrapolar a hardware.
