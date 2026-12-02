# Arquitectura

```mermaid
flowchart LR
    CFG[config/estudio.toml] --> G[guion.py<br/>cámara, objetos, luz]
    G --> E[escena.py<br/>MuJoCo]
    E -->|imagen RGB| S[seguidores.py]
    E -->|máscara verdadera| M[metricas.py]
    S -->|máscara estimada| M
    M --> V[evaluacion.py<br/>JSON]
    S --> R[media.py<br/>vídeo y mosaico]
    E --> R
```

| Módulo | Papel | Necesita gráficos |
| --- | --- | --- |
| `config` | Carga la configuración y separa los bloques de semillas | No |
| `guion` | Trayectoria de cada (semilla, condición), solo números | No |
| `escena` | Renderiza imagen, máscara visible y fracción visible | Sí |
| `seguidores` | Interfaz `iniciar` / `actualizar` y las referencias clásicas | No |
| `seguidor_sam2` | Adaptador causal de SAM 2.1; importa PyTorch | GPU |
| `metricas` | IoU, pérdidas, recuperación y bootstrap | No |
| `evaluacion` | Recorre las secuencias y agrega | Sí |
| `media` | Material visual | Sí |
| `estudio` | Congelado por huellas y ejecución confirmatoria reanudable | Sí |
| `figuras` | Dibuja los resultados guardados; necesita Matplotlib | No |
| `__main__` | Órdenes `evaluar`, `grabar`, `congelar` y `estudio` | Según la orden |

## Interfaz de un seguidor

`iniciar(imagen, mascara)` una vez y `actualizar(imagen) -> mascara` por fotograma, en orden. Una máscara vacía significa «no veo el objetivo». SAM 2.1 es otra clase de `Seguidor` e importa PyTorch solo al pedirlo, para que el resto siga funcionando sin él.

## Unidades y convenios

Metros, eje Z hacia arriba, mesa en z = 0. Ángulos del guion en grados. Imágenes RGB `uint8`; máscaras booleanas. Grupo de geometría 0: mesa y objetivo; grupo 1: todo lo que puede taparlo.

En `degradada`, `escena.secuencia` genera varios guiones desfasados dentro de la exposición, promedia sus imágenes y añade ruido; la máscara sigue siendo la del instante central.


## Recogida con recuperación visual

`Demo.movimiento` coordina la segmentación y las consignas durante la aproximación.
`Celda` ejecuta la trayectoria de cada brazo, interpola las consignas articulares y
simula los contactos. El modo con recuperación ajusta la altura de recogida y depósito
según el tamaño configurado del cubo. La revisión usa la cámara RGB, el área de la máscara y su proyección
XY dentro del banco. El modo con recuperación vuelve a revisar a los 0,50 s
y comprueba la apariencia con el tono visible al seleccionar.

Si se pierde la observación, el brazo vuelve a su pose de aparcamiento con la pinza abierta.
Una sola región compatible en la zona de trabajo permite volver a proponer un clic a SAM 2
y repetir la aproximación. Una identidad ambigua o una segunda pérdida requiere confirmación
humana sobre la imagen actual. Al confirmar, se conserva la posición de las piezas y se
genera otro diagnóstico enlazado con el ciclo anterior.

Los JSONL guardan revisiones con latencia, decisiones, consignas, fases y resultado. Los
contactos y las máscaras de referencia del simulador se usan para evaluar. La comprobación
visual detecta un cambio de apariencia en B usando RGB de la escena y busca estabilidad
en dos capturas consecutivas con el brazo aparcado.
[Protocolo e incidencias](protocolo-reservado.md) · [Resultados](resultados-reservados.md).


## Estado de la demo web

El servidor procesa las solicitudes en serie. Cada brazo tiene una revisión de escena.
La interfaz recibe esa revisión con `GET /banco.png`, en la cabecera `X-Revision-Escena`,
y la envía como `revision` al seleccionar, ejecutar o reiniciar. Cada orden aceptada para
procesamiento emite una revisión nueva. Si una pestaña conserva una revisión anterior, el
servidor responde HTTP 409 y la interfaz vuelve a cargar la escena antes de aceptar otro clic.

El vídeo y el JSONL se sirven por el mismo identificador de ciclo, así una grabación abierta
sigue correspondiendo a su diagnóstico al realizar otro intento. Los ficheros quedan en
`salidas/web/<brazo>/videos/` y `salidas/web/<brazo>/eventos/`. El servidor local conserva
un estado compartido por brazo y serializa el trabajo de MuJoCo.
