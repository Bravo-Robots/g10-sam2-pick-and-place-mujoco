# Encargo de diseño: G10, seguimiento del objeto objetivo

Para la pasada de diseño. Se ejecuta solo cuando el propietario lo pida y con el estudio ya cerrado.

## Lo que hay

- Escena MuJoCo de primitivas (`seguimiento/escena.py`): mesa moteada, tres formas de objeto, barra y pantalla oclusoras. Sin robot.
- Imágenes de 640×480. Material visual: mosaicos y vídeos con contorno verde (verdad) y relleno magenta (estimación).

## Lo que se quiere

- Objetos y banco de trabajo modelados en CAD y Blender, con materiales realistas.
- Brazo SO-101 como oclusor y protagonista, en lugar de la barra.
- Vídeo de demostración 1080p, 30 fps, de 30 a 90 s, comparando los seguidores.
- Colores de superposición que no se confundan con los de los objetos (el magenta se parece a algunos).

## Restricciones

- La escena del estudio **no se modifica**: el acabado es una escena de presentación aparte.
- Si la presentación se evalúa con los seguidores, es un experimento nuevo con su propio protocolo y sus cifras no se mezclan con las del estudio.
- Cada imagen indica si es render o simulación.

## Criterios de aceptación

- Fuentes editables (`.FCStd`, STEP y `.blend`) con unidades en metros o milímetros declaradas.
- Vídeo reproducible con un guion del repositorio.
- Licencia y origen de modelos y texturas de terceros anotados.
