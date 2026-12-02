"""Compone el informe G10, sus tablas y figuras a partir de las evidencias medidas."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image as Imagen
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from seguimiento.metricas import bootstrap

RAIZ = Path(__file__).resolve().parents[1]
AZUL = "#122739"
VERDE = "#176457"
GRIS = "#4b5c69"
SUAVE = "#ecf4f3"
ANCHO = 485
METODOS = {"sam2": "SAM 2.1", "color": "Color", "flujo": "Flujo óptico", "estatico": "Estática"}
CONDICIONES = {
    "nominal": "Nominal",
    "luz_baja": "Baja luz",
    "ruido": "Ruido",
    "gemelo": "Gemelo",
    "combinado": "Combinado",
}
ROBOTS = {"so101": "SO-101", "openarm": "OpenArm v2"}
ENSAYOS = {
    "pinza_abierta": "Pinza abierta",
    "friccion_minima": "Fricción 0,06",
    "giro_amplio": "Giro de 35°",
    "giro_y_friccion": "Giro de 25° + fricción 0,18",
    "sesgo_xy": "Sesgo X de +12 mm",
    "fuera_alcance": "Fuera de alcance (+400 mm)",
}


def cargar(origen, nombre):
    with (origen / f"{nombre}.csv").open(encoding="utf-8", newline="") as fichero:
        return list(csv.DictReader(fichero))


def media(filas, campo):
    validos = [float(fila[campo]) for fila in filas if fila[campo] != ""]
    return mean(validos) if validos else None


def n(valor, dec=3):
    return "—" if valor is None else f"{valor:.{dec}f}".replace(".", ",")


def rango(valores, dec=3):
    return " a ".join(n(v, dec) for v in valores)


def ci(valores):
    return bootstrap(valores, 10000, 0.95, semilla=29)


def parear(filas, base, contraste):
    a = {x["bloque"]: float(x["jf_visible"]) for x in filas if x["metodo"] == base}
    b = {x["bloque"]: float(x["jf_visible"]) for x in filas if x["metodo"] == contraste}
    assert sorted(a) == sorted(b)
    return ci([b[k] - a[k] for k in sorted(a)])


def exitos(filas):
    return sum(x["exito"] == "True" for x in filas)


def figuras(origen, secuencias, contacto):
    carpeta = origen / "figuras"
    carpeta.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.labelcolor": AZUL,
            "xtick.color": AZUL,
            "ytick.color": AZUL,
        }
    )
    fig, eje = plt.subplots(figsize=(8, 3.2), layout="constrained")
    tonos = ["#18786a", "#b36b35", "#476c8d", "#8d9297"]
    centros = np.arange(len(CONDICIONES))
    for j, (metodo, etiqueta) in enumerate(METODOS.items()):
        estimados = [
            ci([float(x["jf_visible"]) for x in secuencias if x["metodo"] == metodo and x["condicion"] == c])
            for c in CONDICIONES
        ]
        y = [x["media"] for x in estimados]
        errores = np.array([[x["media"] - x["ic"][0], x["ic"][1] - x["media"]] for x in estimados]).T
        eje.errorbar(
            centros + (j - 1.5) * 0.14,
            y,
            yerr=errores,
            fmt="o",
            capsize=3,
            color=tonos[j],
            markersize=5,
            label=etiqueta,
        )
    eje.set(xticks=centros, xticklabels=list(CONDICIONES.values()), ylabel="J&F visible", ylim=(0, 1.04))
    eje.grid(axis="y", alpha=0.23)
    eje.legend(loc="upper center", bbox_to_anchor=(0.5, 1.18), ncol=4, frameon=False, fontsize=9)
    fig.savefig(carpeta / "percepcion.png", dpi=180)
    plt.close(fig)

    fig, ejes = plt.subplots(1, 2, figsize=(8, 2.9), sharey=True, layout="constrained")
    for eje, (robot, nombre) in zip(ejes, ROBOTS.items(), strict=True):
        grupos = [
            [float(x["error_deposito_mm"]) for x in contacto if x["robot"] == robot and float(x["friccion"]) == f]
            for f in (0.65, 1.0, 1.3)
        ]
        eje.boxplot(
            grupos,
            tick_labels=["0,65", "1,00", "1,30"],
            patch_artist=True,
            boxprops={"facecolor": "#cbe4e0", "color": VERDE},
            medianprops={"color": AZUL},
        )
        eje.set(title=nombre, xlabel="Fricción deslizante", ylim=(0, 12.5))
        eje.axhline(12, linestyle="--", color="#a55535", linewidth=1)
        eje.grid(axis="y", alpha=0.2)
    ejes[0].set_ylabel("Error de depósito (mm)")
    fig.savefig(carpeta / "contacto.png", dpi=180)
    plt.close(fig)
    return carpeta


def componer(origen, salida):
    contacto, limites, secuencias, frames, integracion = [
        cargar(origen, k) for k in ("contacto", "limites", "secuencias", "fotogramas", "integracion")
    ]
    previo = json.loads((RAIZ / "docs/evidencia/confirmatorio/estudio.json").read_text())
    entorno = json.loads((origen / "entorno.json").read_text())
    assert tuple(map(len, (contacto, limites, secuencias, frames, integracion))) == (108, 24, 192, 4048, 40)
    assert len({f["bloque"] for f in integracion}) == 8 and len(previo["secuencias"]) == 330
    assert all(f["exito"] == "False" for f in limites if f["ensayo"] in {"pinza_abierta", "fuera_alcance"})
    directorio = figuras(origen, secuencias, contacto)
    base = Path("/usr/share/fonts/truetype/dejavu")
    for alias, archivo in (("G10Sans", "DejaVuSans"), ("G10Bold", "DejaVuSans-Bold"), ("G10Serif", "DejaVuSerif")):
        pdfmetrics.registerFont(TTFont(alias, str(base / f"{archivo}.ttf")))
    pdfmetrics.registerFontFamily("G10Sans", normal="G10Sans", bold="G10Bold")
    estilos = {
        "cuerpo": ParagraphStyle(
            "Cuerpo", fontName="G10Sans", fontSize=9.6, leading=15, textColor=colors.HexColor(AZUL), spaceAfter=8
        ),
        "titulo": ParagraphStyle(
            "Título", fontName="G10Serif", fontSize=29, leading=34, textColor=colors.HexColor(AZUL), spaceAfter=13
        ),
        "seccion": ParagraphStyle(
            "Sección", fontName="G10Serif", fontSize=24, leading=30, textColor=colors.HexColor(AZUL), spaceAfter=11
        ),
        "inter": ParagraphStyle(
            "Inter",
            fontName="G10Bold",
            fontSize=11,
            leading=16,
            spaceBefore=9,
            spaceAfter=5,
            textColor=colors.HexColor(VERDE),
        ),
        "etiqueta": ParagraphStyle(
            "Etiqueta", fontName="G10Bold", fontSize=8.5, leading=13, spaceAfter=7, textColor=colors.HexColor(VERDE)
        ),
        "pie": ParagraphStyle(
            "Pie", fontName="G10Sans", fontSize=7.8, leading=12, spaceAfter=9, textColor=colors.HexColor(GRIS)
        ),
        "celda": ParagraphStyle("Celda", fontName="G10Sans", fontSize=8, leading=11, textColor=colors.HexColor(AZUL)),
    }
    historia = []

    def p(texto, estilo="cuerpo"):
        historia.append(Paragraph(texto, estilos[estilo]))

    def pagina(etiqueta, titulo):
        historia.append(PageBreak())
        p(etiqueta, "etiqueta")
        p(titulo, "seccion")

    def tabla(filas, anchos):
        elementos = [[Paragraph(str(c), estilos["celda"]) for c in fila] for fila in filas]
        t = Table(elementos, colWidths=anchos, hAlign="LEFT", repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dcece9")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f8fa")]),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#aecbc5")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        historia.extend((t, Spacer(1, 9)))

    def imagen(ruta, ancho=ANCHO, alto=None):
        with Imagen.open(ruta) as vista:
            x, y = vista.size
        historia.append(Image(str(ruta), width=ancho, height=alto if alto else ancho * y / x, hAlign="CENTER"))
        historia.append(Spacer(1, 6))

    video = [x for x in secuencias if x["metodo"] in METODOS]
    sams = [x for x in video if x["metodo"] == "sam2"]
    correctos = exitos(integracion)

    p("PROYECTO G10  /  INFORME TÉCNICO  /  2 DE DICIEMBRE DE 2026", "etiqueta")
    p("Seguimiento visual y agarre<br/>con dos brazos robotizados", "titulo")
    p("Una evaluación de SAM 2.1 en SO-101 y OpenArm v2", "inter")
    imagen(RAIZ / "docs/evidencia/manipulacion/celdas.webp")
    p("Figura 1. Renders de las dos células con el mismo tablero de 500 × 380 mm y cámara cenital.", "pie")
    p("Resumen", "inter")
    p(
        f"Evaluamos el seguimiento causal de un objeto señalado y la recogida y depósito de dos cubos en MuJoCo. "
        f"El estudio confirmatorio previo contiene 330 secuencias. La extensión expone ocho vídeos base a cinco "
        f"tratamientos y compara cuatro seguidores con tres ablaciones de SAM 2.1. Ejecutamos 108 ciclos de contacto, "
        f"24 pruebas adversas y 40 intentos de integración visual. Los ciclos con coordenada visual completaron "
        f"<b>{correctos}/40</b> depósitos según el criterio compuesto."
    )
    tabla(
        [
            ["Estudio previo", "Seguimiento en la célula", "Pruebas de manipulación"],
            [
                "330 secuencias<br/>11 condiciones",
                "40 casos de vídeo<br/>4.048 registros individuales",
                "108 de contacto<br/>24 adversos y 40 con clic",
            ],
        ],
        [156, 169, 160],
    )
    p("Ámbito: simulación de contacto, vídeo sintético y evaluación de un checkpoint preentrenado.", "pie")

    pagina("01  /  SISTEMA Y DISEÑO", "Del clic al depósito")
    p(
        "SAM 2 admite indicaciones de puntos, cajas o máscaras y utiliza memoria temporal para seguir objetos en "
        "vídeo [1]. G10 emplea SAM 2.1 Hiera-Tiny con un único clic y evalúa por separado la segmentación, la "
        "identidad y el resultado físico. La evaluación principal del paper y G10 usan muestras y protocolos distintos."
    )
    tabla(
        [
            ["Etapa", "Observación", "Prueba y señal de referencia"],
            ["Clic inicial", "RGB cenital, 640 × 480", "Máscara, región J inicial y error de proyección XY"],
            ["Seguimiento", "Vídeo causal", "J, F e identidad frente a máscaras visibles de MuJoCo"],
            [
                "Consigna",
                "Centro de la máscara y plano conocido",
                "Ciclo repetido desde la misma pose, con posición visual",
            ],
            ["Contacto", "Dinámica de los dos montajes", "Contactos, elevación, apoyo, liberación y desplazamientos"],
        ],
        [99, 145, 241],
    )
    p("Montaje y control", "inter")
    p(
        "La cámara mira perpendicularmente al tablero, con un campo vertical de 46°. La intersección del rayo "
        "con la cara superior nominal del cubo proyecta su centro al banco. Cada brazo usa límites, cinemática "
        "inversa y parámetros de pinza propios. El OpenArm utiliza su brazo derecho y compensación de gravedad. "
        "La consigna visual se fija al inicio. El brazo aparca tras liberar la pieza para despejar la cámara."
    )
    p("Separación de los experimentos", "inter")
    p(
        "El barrido cinemático original mide generalización frente a 11 condiciones con máscara inicial perfecta. "
        "El banco nuevo usa siete grados de libertad en el OpenArm y cinco ejes de posicionamiento en el SO-101, "
        "además de sus pinzas. Las cinco condiciones de vídeo comparten tiempos y geometría dentro de cada bloque. "
        "La integración repite el ciclo con la proyección del clic para medir el efecto de la selección."
    )
    p(
        "Unidad estadística: secuencia en el estudio original, bloque físico emparejado en el estudio nuevo. "
        "Los fotogramas de una misma trayectoria aportan observaciones dependientes.",
        "pie",
    )

    pagina("02  /  ESTUDIO CONFIRMATORIO", "Seguimiento en 330 secuencias")
    p(
        "El protocolo se congeló antes de medir. Las 11 condiciones tienen 30 semillas cada una y 120 fotogramas "
        "por secuencia. Los cuatro métodos comparten la máscara verdadera inicial."
    )
    filas = [["Condición", *METODOS.values()]]
    for condicion, datos in previo["resumen"].items():
        filas.append([condicion.replace("_", " "), *[n(datos[m]["iou_con_ausencias"]["media"]) for m in METODOS]])
    tabla(filas, [121, 91, 91, 91, 91])
    p("Tabla 1. IoU medio con ausencias. Para un objeto ausente se premia una predicción vacía.", "pie")
    p("Hipótesis y falsación", "inter")
    p(
        "<b>H1 apoyada.</b> SAM 2.1 supera a la mejor referencia en las once condiciones. La ventaja estimada "
        "oscila entre 0,107 y 0,376. <b>H2 no apoyada.</b> Tras salir del encuadre, CamShift recupera 29/30 "
        "secuencias y SAM 2.1 recupera 28/30. <b>H3 apoyada de forma marginal.</b> Reducir el objeto al 35 % "
        "produce una caída media de 0,052, con IC 95 % de 0,049 a 0,055."
    )
    p(
        "Ejemplos de fallo: confusión con otra taza de aspecto parecido al reentrar y máscaras que incluyen "
        "un gemelo tras un cruce. Las semillas 21000002, 21000020 y 21000003 permiten reproducir esos casos.",
        "pie",
    )

    pagina("03  /  PROTOCOLO DE LA CÉLULA", "Oclusión, gemelos y ruido de cámara")
    p(
        "Dos brazos, dos piezas y dos poses producen ocho bloques. Las cinco condiciones se aplican al mismo "
        "movimiento de cada bloque. La pose cambia ±3/∓2 mm y ±5°. Los píxeles de la otra pieza se etiquetan "
        "para medir errores de identidad."
    )
    tabla(
        [
            ["Condición", "Tratamiento"],
            ["Nominal", "RGB de MuJoCo"],
            ["Baja luz", "Todos los canales multiplicados por 0,38"],
            ["Ruido", "Gaussiano aditivo, σ = 14 niveles por canal"],
            ["Gemelo", "Misma forma y color en las dos piezas"],
            ["Combinado", "Gemelo, baja luz y ruido"],
        ],
        [121, 364],
    )
    p("Métricas", "inter")
    p(
        "<b>J</b> es la intersección sobre la unión de las máscaras. <b>F</b> es la media armónica de precisión "
        "y exhaustividad de sus contornos con tolerancia de seis píxeles. <b>J&amp;F</b> combina ambas métricas "
        "con igual peso. Se promedian a partir del segundo fotograma y solo con ≥60 píxeles visibles."
    )
    p(
        "<b>Recuperación</b> exige J ≥ 0,50 después de una ausencia. <b>Intercambio</b> exige IoU ≥ 0,50 con "
        "la otra pieza y mayor que con el objetivo. La falsa presencia usa el umbral de 60 píxeles predichos "
        "durante ausencias. La pérdida se cuenta si J es inferior a 0,10 con el objetivo visible."
    )
    p("Análisis", "inter")
    p(
        "Los comparadores reciben la máscara inicial del mismo clic. Cada punto de las figuras resume ocho "
        "bloques. Los intervalos bootstrap descriptivos del 95 % usan 10.000 réplicas. Las diferencias usan "
        "parejas del mismo bloque. Los niveles de ruido y luz representan perturbaciones digitales controladas."
    )

    pagina("04  /  RESULTADOS DE VISIÓN", "Segmentación e identidad")
    imagen(directorio / "percepcion.png")
    p(
        "Figura 2. J&amp;F visible. Cada punto promedia ocho bloques. Las barras son intervalos bootstrap del 95 %.",
        "pie",
    )
    filas = [["Condición", *METODOS.values(), "Δ SAM−color"]]
    for c, nombre in CONDICIONES.items():
        grupo = [x for x in video if x["condicion"] == c]
        contraste = parear(grupo, "color", "sam2")
        filas.append(
            [
                nombre,
                *[n(media([x for x in grupo if x["metodo"] == m], "jf_visible")) for m in METODOS],
                f"{n(contraste['media'])}<br/>{rango(contraste['ic'])}",
            ]
        )
    tabla(filas, [108, 70, 65, 77, 65, 100])
    p("Tabla 2. Medias por condición. La última columna muestra diferencia pareada respecto a color e IC 95 %.", "pie")
    filas = [["Método", "J", "F", "Pérdida", "Falsa pres.", "Recup.", "Intercambios"]]
    for m, nombre in METODOS.items():
        grupo = [x for x in video if x["metodo"] == m]
        episodios = sum(int(x["ausencias_recuperables"]) for x in grupo)
        recuperados = sum(
            round(float(x["recuperacion"]) * int(x["ausencias_recuperables"])) for x in grupo if x["recuperacion"]
        )
        filas.append(
            [
                nombre,
                n(media(grupo, "iou_visible")),
                n(media(grupo, "f_visible")),
                n(media(grupo, "tasa_perdida")),
                n(media(grupo, "falsa_presencia")),
                f"{recuperados}/{episodios}",
                str(sum(int(x["intercambios"]) for x in grupo)),
            ]
        )
    tabla(filas, [101, 52, 52, 65, 75, 66, 74])
    p(
        "Tabla 3. Medias sobre los 40 casos. Recuperaciones se cuentan por episodio. Intercambios se cuentan por fotograma.",
        "pie",
    )

    nominal_sam = media([x for x in sams if x["condicion"] == "nominal"], "jf_visible")
    gemelo_sam = media([x for x in sams if x["condicion"] == "gemelo"], "jf_visible")
    p(
        f"Con un gemelo en la bancada, SAM 2.1 pasó de {n(nominal_sam)} a {n(gemelo_sam)} de J&amp;F visible. "
        "Recuperó 8/8 episodios nominales y 2/8 con gemelos. No se registraron intercambios de SAM 2.1 con el criterio de IoU utilizado."
    )

    pagina("05  /  ABLACIONES Y COSTE", "Qué cambia al variar la entrada")
    nominal = [x for x in secuencias if x["condicion"] == "nominal"]
    filas = [["Cambio de SAM 2.1", "J&F visible", "Δ pareada", "IC descriptivo 95 %"]]
    variantes = [
        ("Máscara verdadera", "sam2_mascara_real", "sam2"),
        ("Clic lateral (+12 px)", "sam2_clic_lateral", "sam2"),
        ("1 Hz sobre tiempos comunes", "sam2_1hz", "sam2_2hz_comun"),
    ]
    baseref = media([x for x in nominal if x["metodo"] == "sam2"], "jf_visible")
    filas.append(["Clic original · 2 Hz", n(baseref), "—", "—"])
    rejilla = media([x for x in nominal if x["metodo"] == "sam2_2hz_comun"], "jf_visible")
    filas.append(["2 Hz puntuado en la rejilla de 1 Hz", n(rejilla), "—", "—"])
    for etiqueta, variante, base_metodo in variantes:
        diferencia = parear(nominal, base_metodo, variante)
        filas.append(
            [
                etiqueta,
                n(media([x for x in nominal if x["metodo"] == variante], "jf_visible")),
                n(diferencia["media"]),
                rango(diferencia["ic"]),
            ]
        )
    tabla(filas, [192, 82, 81, 130])
    p(
        "Tabla 4. Ocho vídeos nominales por variante. La prueba a 1 Hz se compara contra 2 Hz puntuado exclusivamente "
        "en los mismos instantes. Se conserva la trayectoria original.",
        "pie",
    )
    filas = [["Método", "Actualizaciones", "Mediana (ms)", "P95 (ms)"]]
    for m, nombre in METODOS.items():
        tiempos = [float(x["latencia_ms"]) for x in frames if x["metodo"] == m]
        filas.append(
            [nombre, str(len(tiempos)), n(float(np.median(tiempos)), 2), n(float(np.percentile(tiempos, 95)), 2)]
        )
    tabla(filas, [140, 111, 117, 117])
    p(
        f"Tabla 5. Reloj de pared para actualizar cada máscara, sin render ni cálculo de métricas. "
        f"Dispositivo: {entorno['gpu'] or entorno['dispositivo']}. PyTorch {entorno['torch']}. "
        f"Pico de memoria asignada por PyTorch: {n(entorno['memoria_pico_mib'], 1)} MiB."
    )
    tiempos = [float(x["clic_ms"]) for x in integracion]
    p(
        f"La mediana del clic inicial fue {n(float(np.median(tiempos)), 1)} ms. El modelo se calentó antes del barrido. "
        "La cadencia de evaluación de 2 Hz fija los instantes de vídeo y la latencia mide cómputo. El rendimiento "
        "integral requiere capturar, segmentar, planificar y mover el brazo."
    )

    pagina("06  /  RESULTADOS DE MANIPULACIÓN", "Contacto, precisión y controles negativos")
    imagen(directorio / "contacto.png")
    p(
        "Figura 3. Distribución del error en los 108 ensayos de contacto. La línea discontinua fija el límite de 12 mm.",
        "pie",
    )
    filas = [["Brazo", "Éxitos", "Mediana de error XY", "Mayor error XY"]]
    for robot, nombre in ROBOTS.items():
        datos = [x for x in contacto if x["robot"] == robot]
        errores = [float(x["error_deposito_mm"]) for x in datos if x["error_deposito_mm"]]
        filas.append(
            [
                nombre,
                f"{exitos(datos)}/{len(datos)}",
                n(float(np.median(errores)), 2) + " mm",
                n(max(errores), 2) + " mm",
            ]
        )
    tabla(filas, [127, 79, 156, 123])
    filas = [["Prueba adversa", "SO-101", "OpenArm v2", "Primer criterio de fallo observado"]]
    for clave, etiqueta in ENSAYOS.items():
        datos = [x for x in limites if x["ensayo"] == clave]
        fallos = Counter(x["fallo"] for x in datos if x["fallo"])
        filas.append(
            [
                etiqueta,
                *[f"{exitos([x for x in datos if x['robot'] == r])}/2" for r in ROBOTS],
                ", ".join(f"{f} ({k})" for f, k in fallos.most_common()) or "—",
            ]
        )
    tabla(filas, [171, 69, 82, 163])
    p(
        "Tabla 6. Éxito compuesto por brazo. La serie adversa se definió tras el barrido local. Las órdenes de "
        "400 mm se puntúan como fallos de planificación; la pinza abierta sirve como control de agarre.",
        "pie",
    )

    pagina("07  /  INTEGRACIÓN VISUAL", "Aciertos de la tarea y fallos del seguimiento")
    filas = [["Condición", "SO-101", "OpenArm v2", "Mediana error de selección"]]
    for clave, etiqueta in CONDICIONES.items():
        casos = [x for x in integracion if x["condicion"] == clave]
        errores = [float(x["error_xy_mm"]) for x in casos if x["error_xy_mm"]]
        filas.append(
            [
                etiqueta,
                *[f"{exitos([x for x in casos if x['robot'] == r])}/4" for r in ROBOTS],
                n(float(np.median(errores)), 2) + " mm" if errores else "—",
            ]
        )
    tabla(filas, [122, 82, 105, 176])
    fallos = Counter(x["fallo"] for x in integracion if x["exito"] != "True")
    p(
        f"Tabla 7. Depósitos que cumplen los cinco criterios. Total {correctos}/40. "
        + (
            "Fallos por primera causa: " + ", ".join(f"{f} ({k})" for f, k in fallos.most_common()) + "."
            if fallos
            else "Todas las selecciones admitidas completaron el ciclo."
        ),
        "pie",
    )
    comparables = [x for x in sams if x["j_final"]]
    peor = min(comparables, key=lambda x: float(x["j_final"]))
    mejor = max((x for x in comparables if x["condicion"] == "nominal"), key=lambda x: float(x["j_final"]))
    for caso, etiqueta in ((mejor, "Buen ajuste al final"), (peor, "Peor ajuste al final")):
        mosaico = origen / "mosaicos" / f"{caso['bloque']}_{caso['condicion']}.jpg"
        imagen(mosaico, ancho=350)
        p(
            f"{etiqueta}. {ROBOTS[caso['robot']]}, pieza {caso['pieza']}, {CONDICIONES[caso['condicion']].lower()}, "
            f"J final = {n(float(caso['j_final']))}. Izquierda: máscara visible verdadera. Derecha: SAM 2.1.",
            "pie",
        )
    p(
        "El éxito de la tarea depende de la consigna inicial. Los rastros posteriores permiten identificar pérdidas "
        "visuales incluso en ciclos con un depósito correcto."
    )

    pagina("08  /  LÍMITES Y REPRODUCIBILIDAD", "Qué se puede reproducir")
    p(
        "Los escenarios cubren dos montajes, cubos de 30 mm, una cámara calibrada ideal y un punto inicial "
        "generado a partir del objeto visible. Las perturbaciones de iluminación, ruido y fricción se conocen. "
        "Las cifras no caracterizan un sensor real, la calibración del modelo respecto del hardware ni tiempos "
        "de interacción de operadores. El seguidor de vídeo se usó sin ajustar los pesos."
    )
    p("Datos disponibles", "inter")
    tabla(
        [
            ["Archivo", "Contenido"],
            ["contacto.csv / limites.csv", "108 escenarios factoriales y 24 controles adversos"],
            ["integracion.csv", "40 intentos, píxel inicial, precisión XY y resultado físico"],
            ["secuencias.csv", "192 filas de evaluación, con recuperación y latencia"],
            ["fotogramas.csv", "4.048 actualizaciones con métricas por método y visibilidad"],
            ["entorno.json", "Versiones del entorno, huellas SHA-256 y memoria de PyTorch"],
            ["mosaicos/ y figuras/", "40 vistas finales y gráficos reproducibles"],
        ],
        [171, 314],
    )
    p("Reproducción", "inter")
    for orden in (
        "python -m seguimiento.ensayo_celda contacto salidas/evaluacion/resultados",
        "python -m seguimiento.ensayo_celda video salidas/evaluacion/resultados --dispositivo cuda",
        "python -m seguimiento.ensayo_limites salidas/evaluacion/resultados",
    ):
        p(orden, "pie")
    p(
        "Los protocolos de la célula, los casos adversos y la instalación se incluyen en el paquete. El informe "
        "se genera con los CSV, el estudio congelado y el script de composición."
    )
    p("Referencias", "inter")
    p(
        "[1] Ravi et al. (2024). SAM 2: Segment Anything in Images and Videos. "
        '<link href="https://arxiv.org/abs/2408.00714v2" color="#176457">arXiv:2408.00714v2</link>. '
        '[2] <link href="https://github.com/davisvideochallenge/davis2017-evaluation" color="#176457">Evaluación DAVIS 2017</link>. '
        '[3] <link href="https://github.com/facebookresearch/sam2" color="#176457">Repositorio oficial de SAM 2</link>.',
        "pie",
    )

    def marco(canvas, doc):
        ancho, _ = A4
        canvas.setTitle("G10 | Seguimiento visual y agarre con dos brazos robotizados")
        canvas.setFont("G10Sans", 8)
        canvas.setFillColor(colors.HexColor(GRIS))
        canvas.drawString(55, 30, "G10  /  Evaluación reproducible · Simulación MuJoCo")
        canvas.drawRightString(ancho - 55, 30, str(doc.page))
        canvas.setStrokeColor(colors.HexColor("#cddbdd"))
        canvas.line(55, 44, ancho - 55, 44)

    salida.parent.mkdir(parents=True, exist_ok=True)
    documento = SimpleDocTemplate(
        str(salida), pagesize=A4, leftMargin=55, rightMargin=55, topMargin=53, bottomMargin=57
    )
    documento.build(historia, onFirstPage=marco, onLaterPages=marco)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datos", type=Path)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    componer(args.datos, args.pdf)


if __name__ == "__main__":
    main()
