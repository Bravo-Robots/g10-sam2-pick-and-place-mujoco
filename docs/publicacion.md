# G10 · Publicación de v0.3.2

| Entrega | Destino | Contenido |
| --- | --- | --- |
| GitHub de David | `david2526IA/sam2-robot-manipulation` | Código, demo, protocolos, datos, informe y evidencia gráfica. Autoría visible de David. |
| GitHub de Bravo Robots | `Bravo-Robots/g10-sam2-pick-and-place-mujoco` | La misma revisión de código y pruebas, con README y cita para Bravo Robots. |
| Hugging Face | `bravo-robots/g10-sam2-pick-and-place-mujoco` | Trece configuraciones de evaluación, informe, protocolos, licencias y vídeos. |

El ZIP de diseño es un activo de la release de GitHub e incluye Blender, FreeCAD, STEP, renders y licencias.
El código de exportación forma parte del repositorio. La [guía de la célula](../diseno/README.md) fija
las revisiones públicas de ambos modelos MJCF. El checkpoint de SAM 2.1 se descarga por separado.

## Preparar el paquete desde la revisión versionada

```bash
python -m diseno.empaquetar_publicacion salidas/publicacion/entrega-v0.3.2 --diseno salidas/publicacion/diseno
cd salidas/publicacion/entrega-v0.3.2
sha256sum -c SHA256SUMS.txt
```

La carpeta queda con un ZIP por destino. La raíz del ZIP de Hugging Face es la raíz del repositorio del
dataset, con `README.md`, `data/`, `media/`, `documentacion/` y `licencias/`. GitHub recibe la
revisión de código o el contenido descomprimido de su ZIP. La visibilidad es la que se configure al
publicar cada repositorio.

[Guía de GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) ·
[Configuración tabular de Hugging Face](https://huggingface.co/docs/hub/datasets-manual-configuration)
