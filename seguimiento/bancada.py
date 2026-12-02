"""Dimensiones y materiales de la bancada G10 en unidades SI."""

from dataclasses import dataclass

# Valores sRGB y acabado para el simulador y los archivos de diseño.
MATERIALES = {
    "aluminio": ((0.57, 0.63, 0.68), 0.78, 0.38),
    "canal": ((0.10, 0.13, 0.17), 0.43, 0.52),
    "placa": ((0.22, 0.27, 0.29), 0.58, 0.44),
    "goma": ((0.15, 0.18, 0.20), 0.05, 0.77),
    "inox": ((0.61, 0.65, 0.69), 0.82, 0.27),
    "carcasa": ((0.13, 0.16, 0.21), 0.23, 0.43),
    "vidrio": ((0.12, 0.27, 0.35), 0.32, 0.14),
    "indicador": ((0.17, 0.72, 0.53), 0.04, 0.30),
    "zona_b": ((0.18, 0.45, 0.35), 0.05, 0.70),
    "rotulo": ((0.52, 0.59, 0.63), 0.05, 0.63),
}

TAMANO_MESA = (0.500, 0.380, 0.018)
CAMARA = (0.062, 0.006, 0.40)
CAMARA_FOVY = 46.0


@dataclass(frozen=True)
class Componente:
    """Primitiva centrada, con semimedidas o radio y semialtura."""

    nombre: str
    centro: tuple[float, float, float]
    medida: tuple[float, ...]
    material: str
    forma: str = "box"


def componentes() -> list[Componente]:
    """Devuelve bancada, bastidor, soporte óptico y pequeños herrajes."""
    piezas = [
        Componente("tablero", (0.0, 0.0, 0.009), (0.25, 0.19, 0.009), "placa"),
        Componente("tapete", (0.084, -0.003, 0.01795), (0.118, 0.132, 0.00018), "goma"),
        Componente("riel_posterior", (0.0, 0.167, -0.015), (0.23, 0.020, 0.015), "aluminio"),
        Componente("riel_frontal", (0.0, -0.167, -0.015), (0.23, 0.020, 0.015), "aluminio"),
        Componente("columna_gantry", (0.217, 0.149, 0.247), (0.020, 0.020, 0.221), "aluminio"),
        Componente("travesano_gantry", (0.141, 0.149, 0.461), (0.096, 0.018, 0.018), "aluminio"),
        Componente("voladizo_gantry", (0.062, 0.076, 0.461), (0.016, 0.088, 0.016), "aluminio"),
        Componente("placa_anclaje", (0.217, 0.149, 0.023), (0.029, 0.035, 0.005), "inox"),
        Componente("cartela_gantry", (0.209, 0.144, 0.061), (0.006, 0.031, 0.030), "inox"),
        Componente("soporte_camara", (0.062, 0.006, 0.440), (0.016, 0.012, 0.008), "inox"),
        Componente("camara_rgb", (0.062, 0.006, 0.422), (0.023, 0.016, 0.012), "carcasa"),
        Componente("objetivo", (0.062, 0.006, 0.405), (0.012, 0.005), "canal", "cylinder"),
        Componente("cristal", (0.062, 0.006, 0.4005), (0.008, 0.0004), "vidrio", "cylinder"),
        Componente("led_camara", (0.079, 0.006, 0.409), (0.0015, 0.001), "indicador", "cylinder"),
        Componente("cable_columna", (0.231, 0.168, 0.263), (0.0025, 0.0025, 0.185), "goma"),
        Componente("cable_superior", (0.152, 0.166, 0.473), (0.081, 0.0025, 0.0025), "goma"),
        Componente("cable_voladizo", (0.071, 0.084, 0.468), (0.0025, 0.078, 0.0025), "goma"),
        Componente("barra_luz", (0.117, 0.064, 0.443), (0.010, 0.069, 0.006), "carcasa"),
        Componente("difusor", (0.117, 0.064, 0.437), (0.008, 0.064, 0.001), "rotulo"),
    ]
    for lado in (-1, 1):
        x = lado * 0.222
        piezas.append(Componente(f"riel_lateral_{lado}", (x, 0.0, -0.015), (0.019, 0.148, 0.015), "aluminio"))
        for frente in (-1, 1):
            y = frente * 0.164
            n = f"{lado}_{frente}"
            piezas.extend(
                (
                    Componente(f"pata_{n}", (x, y, -0.061), (0.016, 0.016, 0.039), "aluminio"),
                    Componente(f"pie_{n}", (x, y, -0.105), (0.024, 0.006), "goma", "cylinder"),
                    Componente(f"tornillo_{n}", (x, y, 0.0187), (0.0032, 0.001), "inox", "cylinder"),
                )
            )
    for signo in (-1, 1):
        i = str(signo)
        piezas.extend(
            (
                Componente(
                    f"ranura_columna_{i}", (0.217 + signo * 0.010, 0.1287, 0.25), (0.0017, 0.0005, 0.208), "canal"
                ),
                Componente(
                    f"ranura_voladizo_{i}", (0.062 + signo * 0.009, 0.08, 0.4772), (0.0014, 0.081, 0.0005), "canal"
                ),
                Componente(
                    f"limite_tapete_{i}", (0.084 + signo * 0.115, -0.003, 0.0182), (0.0006, 0.130, 0.00015), "rotulo"
                ),
                Componente(
                    f"tornillo_gantry_{i}", (0.217, 0.149 + signo * 0.027, 0.028), (0.003, 0.001), "inox", "cylinder"
                ),
            )
        )
    for marca in range(10):
        largo = 0.003 if marca % 5 == 0 else 0.0017
        piezas.append(
            Componente(f"marca_{marca}", (0.018 + marca * 0.012, -0.127, 0.0182), (0.0005, largo, 0.00014), "rotulo")
        )
    return piezas
