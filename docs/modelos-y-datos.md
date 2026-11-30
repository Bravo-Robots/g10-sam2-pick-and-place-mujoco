# Modelos y datos

## Datos

Todas las imágenes y máscaras se generan con MuJoCo a partir de (semilla, condición); no se guardan en el repositorio ni se usan datos de terceros ni de cámara.

| Bloque | Primera semilla | Secuencias por condición | Uso |
| --- | ---: | ---: | --- |
| Desarrollo | 91 000 000 | 4 | Programar y ajustar la escena |
| Confirmatorio | 21 000 000 | 30 | Estudio del 30/11/2026 |

## Modelos

| Dato | Valor |
| --- | --- |
| Código | `facebookresearch/sam2`, commit `2b90b9f5ceec907a1c18123530e92e794ad901a4` (15/12/2024) |
| Pesos | `sam2.1_hiera_tiny.pt`, 156 008 466 bytes |
| Origen | `https://dl.fbaipublicfiles.com/segment_anything_2/092824/sam2.1_hiera_tiny.pt` |
| SHA-256 | `7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69`, calculado sobre la descarga; en lo consultado del README oficial no aparece una suma con la que contrastarlo |
| Licencia | Apache 2.0 para código y pesos, según el README oficial |
| Configuración | `configs/sam2.1/sam2.1_hiera_t.yaml` |
| PyTorch | 2.11.0+cu128 y torchvision 0.26.0+cu128, con las sumas SHA-256 del índice oficial comprobadas |

Guarda los pesos en `modelos/`, que Git ignora. El adaptador comprueba la suma antes de cargarlos. No se ha entrenado ni ajustado ningún modelo. Los seguidores clásicos no tienen pesos.

## Equipo de las cifras de desarrollo

Portátil Windows con Intel de 14.ª generación y RTX 5070 Laptop de 8 GB. Los seguidores clásicos corren en CPU y SAM 2.1 en la GPU, con precisión mixta `bfloat16`. Versiones y memoria: ver el JSON de evidencia. Las latencias de desarrollo se midieron con el equipo ocupado. En el estudio, la GPU estaba libre al empezar y el mismo proceso renderizaba las escenas: ver la [discusión](discusion.md). Ninguna conclusión depende de ellas.
