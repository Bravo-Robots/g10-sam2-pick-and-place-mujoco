# G10 · Reproducir la evaluación de SAM 2.1 en los dos brazos

La extensión evalúa visión y manipulación con el SO-101 y el brazo derecho de OpenArm v2 en MuJoCo.
El estudio previo conserva su [protocolo congelado](protocolo.md) y sus [330 secuencias](evidencia/confirmatorio/estudio.json).

## Insumos

Prepara las dependencias, el checkpoint SAM 2.1 Hiera-Tiny y los dos archivos MJCF con sus mallas según
[la guía de la célula](../diseno/README.md). Usa las variantes de los modelos descritas allí. El benchmark
se ejecutó con PyTorch 2.10.0+cu128 en una RTX 4090 Laptop. También admite CPU con mayor tiempo de ejecución.
Las huellas de los archivos usados y las versiones se incluyen en `entorno.json`.

Instala las dependencias del informe tras activar el mismo entorno.

```bash
uv pip install -r requirements-informe.txt
```

## Ejecutar los barridos y el informe

Lee el [protocolo de la célula](protocolo-celda.md) y el [protocolo adverso](protocolo-limites.md)
para ver los tratamientos, el esquema de muestras y los criterios. Desde la raíz:

```bash
export MUJOCO_GL=egl
python -m seguimiento.ensayo_celda contacto salidas/evaluacion/resultados
python -m seguimiento.ensayo_celda video salidas/evaluacion/resultados --dispositivo cuda
python -m seguimiento.ensayo_limites salidas/evaluacion/resultados
python -m diseno.informe_evaluacion salidas/evaluacion/resultados output/pdf/G10_evaluacion_SAM2.pdf
```

`entorno.json` incluye hashes del código y del protocolo. La latencia dependerá de la carga del equipo.
Los tres barridos conservan los resultados por ensayo. En la tabla por fotograma, el área de verdad
permite interpretar los casos de oclusión, y el IoU con la otra pieza documenta los intercambios.
