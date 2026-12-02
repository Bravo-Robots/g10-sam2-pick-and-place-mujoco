# Protocolo G10 · Validación de la célula robotizada

Diseño fijado el 2 de diciembre de 2026 antes del barrido. Extensión exploratoria en simulación.
El estudio publicado de 330 secuencias conserva su protocolo y su huella propios.

## Unidades experimentales

- **Contacto (108 ciclos):** SO-101 y brazo derecho de OpenArm v2 × dos piezas × tres desplazamientos XY
  (nominal, +4/−3 mm y −4/+3 mm) × tres giros en planta (−8°, 0°, +8°) × tres coeficientes de fricción
  (0,65, 1,00 y 1,30). La consigna usa la posición XY simulada. Solo cambia la componente deslizante de
  la fricción del cubo objetivo y las dos superficies de agarre. Se puntúan todos los ciclos.
- **Vídeo (40 condiciones de vídeo):** ocho bloques físicos (dos robots × dos piezas × dos poses),
  cada uno visto en cinco condiciones. Poses: −3/+2 mm a −5° y +3/−2 mm a +5°, con fricción 1,30.
  Captura cenital 640 × 480 a 2 Hz en los mismos instantes de una trayectoria con consigna XY conocida.
- **Integración (40 ciclos):** usa la máscara producida por un clic en cada condición de vídeo para estimar la
  coordenada XY y repite el ciclo físico desde el mismo estado. El seguimiento después del clic se mide en
  el vídeo común, en paralelo a esta prueba. Si se rechaza la máscara o falla la planificación, cuenta
  como fallo de integración. El contacto y la posición reales se usan para puntuar, sin realimentarlos al brazo.

## Tratamientos y comparadores

Las cinco variantes son nominal, baja luz (RGB × 0,38), ruido (gaussiano σ = 14 niveles por canal),
gemelo (ambos cubos con el color del objetivo) y combinación de los tres estresores. Las máscaras del
simulador representan geometría visible. El ruido usa una semilla por bloque, idéntica donde se reutiliza el
tratamiento. El clic inicial se aproxima al centro geométrico de la máscara con un desplazamiento fijo de
hasta 3 px por eje y elige su píxel interior más cercano. Sirve como estímulo controlado.

SAM 2.1 Hiera-Tiny, CamShift por color, Lucas–Kanade y máscara estática reciben el mismo vídeo causal.
Los comparadores clásicos se inicializan con la máscara RGB obtenida mediante el clic de SAM 2.1.
Sobre los ocho vídeos nominales se miden tres modificaciones de SAM 2.1: máscara inicial verdadera,
clic 12 px más a la derecha (ajustado al píxel interior más cercano), y 1 Hz. La comparación de cadencia
puntúa 1 y 2 Hz sobre los mismos instantes válidos de 1 Hz.

## Métricas y criterios

Se puntúa a partir del segundo fotograma. J es la intersección sobre unión y F la medida armónica de
precisión y exhaustividad del contorno con un umbral de 6 píxeles (0,75 % de la diagonal de imagen).
J, F y J&F se promedian por secuencia únicamente en los fotogramas con al menos 60 píxeles visibles.
Pérdida: J < 0,10 con objetivo visible. Falsa presencia: al menos 60 píxeles predichos durante la ausencia.
Intercambio: el IoU con la otra pieza es ≥ 0,50 y supera el IoU con el objetivo. Recuperación: algún
J ≥ 0,50 en el tramo visible posterior a una ausencia. Los datos se conservan por fotograma y por ensayo.

El ciclo se considera exitoso si hay contacto con ambos dedos, una elevación ≥ 25 mm, la pieza acaba
apoyada y libre a ≤ 12 mm del destino y la pieza vecina se mueve ≤ 2 mm. Se informa también la latencia
de actualización (mediana y P95 en reloj de pared), el coste del clic y la memoria pico de PyTorch.

Los intervalos descriptivos bootstrap del 95 % remuestrean los ocho bloques completos, con 10.000
réplicas y semilla 29. Las diferencias SAM 2.1 − color y las de cada ablación se calculan pareadas.
Son comparaciones exploratorias sobre dos montajes y dos cubos. No se estiman tasas de éxito en
hardware ni se infiere significación estadística.
