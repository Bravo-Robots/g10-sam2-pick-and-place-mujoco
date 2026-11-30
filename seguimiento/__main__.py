"""Interfaz de órdenes: ``python -m seguimiento <orden>``.

Órdenes:
    evaluar   compara los seguidores en las secuencias de desarrollo y guarda un JSON
    grabar    escribe vídeo y mosaico de una secuencia
    congelar  anota las huellas del protocolo y del código antes del estudio
    estudio   ejecuta las semillas confirmatorias; exige las huellas intactas

Solo ``estudio`` usa las semillas confirmatorias.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from .config import cargar, semillas
from .guion import CONDICIONES
from .seguidores import DISPONIBLES, SEGUIDORES

RAIZ = Path(__file__).resolve().parent.parent
SALIDAS = RAIZ / "salidas"


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    """Define y lee las opciones."""
    parser = argparse.ArgumentParser(
        prog="seguimiento", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ordenes = parser.add_subparsers(dest="orden", required=True)
    comun = argparse.ArgumentParser(add_help=False)
    comun.add_argument("--seguidores", nargs="+", choices=DISPONIBLES, default=list(SEGUIDORES))
    comun.add_argument("--fotogramas", type=int, help="longitud distinta de la configurada")

    evaluar = ordenes.add_parser("evaluar", parents=[comun], help="comparación con semillas de desarrollo")
    evaluar.add_argument("--condiciones", nargs="+", choices=CONDICIONES, default=list(CONDICIONES))
    evaluar.add_argument("--secuencias", type=int, help="cuántas semillas de desarrollo usar")
    evaluar.add_argument("--salida", type=Path, default=SALIDAS / "desarrollo.json")

    grabar = ordenes.add_parser("grabar", parents=[comun], help="vídeo y mosaico de una secuencia")
    grabar.add_argument("--condicion", choices=CONDICIONES, default="oclusion")
    grabar.add_argument("--indice", type=int, default=0, help="posición dentro de las semillas de desarrollo")
    grabar.add_argument("--salida", type=Path, default=SALIDAS)
    ordenes.add_parser("congelar", help="anota las huellas antes del estudio")
    ordenes.add_parser("estudio", help="estudio confirmatorio, reanudable")
    args = parser.parse_args(argv)
    if getattr(args, "fotogramas", None) is not None and args.fotogramas < 2:
        parser.error("--fotogramas debe ser 2 o más")
    return args


def _tabla(resumen: dict) -> str:
    """Tabla de texto con las métricas principales."""
    filas = [f"{'condición':<14}{'seguidor':<10}{'IoU vis.':>9}{'IoU aus.':>9}{'pérdida':>9}{'ms':>8}"]
    for condicion, seguidores in resumen.items():
        for nombre, m in seguidores.items():
            celdas = [m[k]["media"] for k in ("iou_visible", "iou_con_ausencias", "tasa_perdida")]
            numeros = "".join(f"{'—':>9}" if v is None else f"{v:>9.3f}" for v in celdas)
            filas.append(f"{condicion:<14}{nombre:<10}{numeros}{m['latencia_ms_mediana']['media']:>8.2f}")
    return "\n".join(filas)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada. El renderizado se importa solo cuando hace falta."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # consola de Windows
    args = _argumentos(argv)
    config = cargar()
    disponibles = semillas(config)

    if args.orden in ("congelar", "estudio"):
        from . import estudio

        try:
            if args.orden == "congelar":
                print(estudio.congelar(RAIZ))
                return 0
            inicio = time.perf_counter()
            informe = estudio.ejecutar(
                config,
                RAIZ,
                progreso=lambda m: print(f"[{time.perf_counter() - inicio:7.1f} s] {m}", flush=True),
            )
        except estudio.ProtocoloError as error:
            print(error, file=sys.stderr)
            return 2
        print(_tabla(informe["resumen"]))
        for nombre, valor in informe["veredictos"].items():
            print(f"{nombre}: {'sin datos' if valor is None else 'apoyada' if valor else 'NO apoyada'}")
        print(f"Datos en {RAIZ / estudio.RESULTADOS}")
    elif args.orden == "evaluar":
        from .evaluacion import ejecutar

        total = len(disponibles) if args.secuencias is None else args.secuencias
        if not 1 <= total <= len(disponibles):
            print(f"--secuencias debe estar entre 1 y {len(disponibles)}", file=sys.stderr)
            return 2
        inicio = time.perf_counter()
        informe = ejecutar(
            config,
            disponibles[:total],
            args.condiciones,
            args.seguidores,
            progreso=lambda m: print(f"[{time.perf_counter() - inicio:6.1f} s] {m}", flush=True),
            fotogramas=args.fotogramas,
        )
        informe["bloque"] = "desarrollo"  # estas cifras no son resultados del estudio
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(informe, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(_tabla(informe["resumen"]))
        print(f"DESARROLLO (no son resultados del estudio). Datos en {args.salida}")
    else:
        from .media import grabar

        if not 0 <= args.indice < len(disponibles):
            print(f"--indice debe estar entre 0 y {len(disponibles) - 1}", file=sys.stderr)
            return 2
        for ruta in grabar(
            disponibles[args.indice], args.condicion, args.seguidores, config, args.salida, args.fotogramas
        ):
            print(ruta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
