# Validación física del SO-101

**Estado.** La comprobación de este equipo detectó la cámara Logitech C920. No había
un adaptador serie del bus de servos visible en USB ni dispositivos `ttyACM` o
`ttyUSB`. Quedan pendientes la conexión del brazo, la integración del control real y
las mediciones físicas. La web actual mueve los brazos de MuJoCo.

1. Conecta y calibra el SO-101 seguidor siguiendo el procedimiento del fabricante
   y de LeRobot. Anota el puerto, las versiones, los límites articulares y la pose de
   aparcamiento. Verifica los límites, la parada del supervisor y la apertura de la
   pinza en modo supervisado antes de conectar el controlador visual.
   [Guía del SO-101 en LeRobot](https://huggingface.co/docs/lerobot/en/so101).
2. Monta la cámara en una posición fija. Trabaja con una altura de pieza conocida.
   Mide al menos cuatro marcas bien distribuidas en el plano superior del cubo.
   Mantén la resolución, el enfoque y el recorte durante la sesión. Si rectificas la
   distorsión, usa puntos rectificados tanto para ajustar como para comprobar.
3. Reserva al menos cuatro marcas físicas diferentes para comprobar el ajuste.
   En ambos archivos usa la cabecera `u_px,v_px,x_mm,y_mm`. El origen XY del banco
   debe corresponder al utilizado por el controlador. El informe conserva el error
   por punto, RMSE, máximo y matriz. Este piloto propone un error máximo de 3 mm.

   ```bash
   python -m seguimiento.calibracion_plano ajuste.csv comprobacion.csv salidas/hardware/calibracion.json
   ```

4. Valida la correspondencia entre las coordenadas del banco y la punta de la pinza
   con trayectorias lentas, en vacío y en supervisión. Mide latencia de adquisición,
   segmentación y respuesta del brazo en tiempo real antes de fijar ventanas.
   Prepara los desplazamientos con un útil fuera de la zona de paso de la pinza.
   Usa dos piezas identificables para un evaluador, incluso en la prueba de gemelos.
5. Prepara cinco repeticiones por modo en cada escenario, con orden alternado
   y posición inicial medida. Usa cubos de 30 mm primero. Casos mínimos por modo:
   nominal, desplazamiento después del clic, desplazamiento después de la primera
   revisión, oclusión breve con colores distintos y oclusión breve con aspecto igual.
   Registra aparte las reanudaciones por un segundo clic.

| Variable | Medición en el banco |
| --- | --- |
| Identidad y agarre | Pieza correcta entre ambos dedos según vídeo lateral |
| Elevación | Altura de la base de la pieza sobre el tablero, umbral de 25 mm |
| Depósito | Distancia XY al centro de destino, umbral de 12 mm |
| Apoyo y liberación | Pieza apoyada tras retirar la pinza y sin contacto con los dedos |
| Pieza vecina | Máximo desplazamiento observado durante el ciclo, umbral de 2 mm |
| Oclusión y pausa | Instantes de pérdida, retirada, cierre y confirmación; guarda el vídeo |
| Latencia | Interpretación del frame, actualización de consigna y duración total |

Guarda una fila por intento con estos campos junto al diagnóstico y el vídeo:
`robot,modo,caso,repeticion,identidad_correcta,contacto_ambos_dedos,elevacion_mm,
error_deposito_mm,movimiento_vecina_mm,apoyada,liberada,fase_cierre,decision,
duracion_s,latencia_revision_ms,ciclo_id`. Presenta los resultados físicos en una tabla
propia y utiliza los mismos umbrales de [la comparación en MuJoCo](protocolo-reservado.md).
