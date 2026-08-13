"""Interfaz de línea de comandos de grid-core."""

import argparse
import os
import sys
from pathlib import Path

from grid_core.calidad.boletin import emitir_boletin
from grid_core.comandos.migrar_master import migrar
from grid_core.db import DSN_POR_DEFECTO, conectar
from grid_core.migraciones import aplicar_esquema


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="grid", description="Capacidad de la red española")
    parser.add_argument("--dsn", default=os.environ.get("GRID_DSN", DSN_POR_DEFECTO))
    sub = parser.add_subparsers(dest="comando", required=True)

    migrar_cmd = sub.add_parser("migrar", help="carga el master v2.2 en PostGIS")
    migrar_cmd.add_argument("--master", required=True, help="ruta del subestaciones_master.json")
    migrar_cmd.add_argument("--rehacer", action="store_true",
                            help="reescribe periodos ya cargados")

    sub.add_parser("salud", help="boletín de salud del dato")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)

    with conectar(args.dsn) as conn:
        aplicar_esquema(conn)

        if args.comando == "migrar":
            resumen = migrar(conn, Path(args.master), rehacer=args.rehacer)
            print(f"{resumen.subestaciones} subestaciones, {resumen.nudos} nudos, "
                  f"{resumen.capacidades} registros de capacidad, "
                  f"{resumen.capacidades_rdt} registros de capacidad de transporte (RDT)")
            print(f"reparadas: {resumen.coordenadas_reparadas} coordenadas, "
                  f"{resumen.ccaa_reparadas} CCAA")
            print(f"nudos declarados que REE no publica: {resumen.referencias_huerfanas} "
                  "(enlace suelto, nombre conservado)")
            if resumen.nudos_sin_capacidad_leida:
                print(f"AVISO: {resumen.nudos_sin_capacidad_leida} nudos de transporte "
                      "traen capacidad en el esquema propio de REE, que aun no se interpreta. "
                      "Su capacidad NO esta cargada: no la confundas con cero.")
            print(resumen.boletin.como_texto())
            return 0

        if args.comando == "salud":
            print(emitir_boletin(conn).como_texto())
            return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
