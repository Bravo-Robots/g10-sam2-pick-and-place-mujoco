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
