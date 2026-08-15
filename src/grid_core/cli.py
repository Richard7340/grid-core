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

    ingerir_cmd = sub.add_parser("ingerir", help="descarga y carga la capacidad publicada")
    ingerir_cmd.add_argument("--fuente", help="código de la distribuidora, p. ej. R1-299")
    ingerir_cmd.add_argument("--periodo", help="AAAA-MM; si se omite, el más reciente")
    ingerir_cmd.add_argument("--todas", action="store_true", help="todas las fuentes conocidas")

    mensual_cmd = sub.add_parser(
        "mensual", help="el ciclo completo: descarga todo, compara y redacta el boletín"
    )
    mensual_cmd.add_argument("--periodo", help="AAAA-MM; si se omite, el último publicado")
    mensual_cmd.add_argument("--umbral", type=float, default=5.0,
                             help="MW mínimos para considerar que un cambio es noticia")

    transporte_cmd = sub.add_parser(
        "transporte", help="carga la capacidad de la red de transporte de REE"
    )
    transporte_cmd.add_argument("--periodo", help="AAAA-MM; si se omite, el más reciente")
    transporte_cmd.add_argument("--desde", help="AAAA-MM para recuperar histórico")
    transporte_cmd.add_argument("--rehacer", action="store_true")

    cnmc_cmd = sub.add_parser(
        "cnmc", help="carga y contrasta con el servicio público de la CNMC"
    )
    cnmc_cmd.add_argument("--servicio", choices=("gen", "dem"), default="gen",
                          help="generación o demanda; la CNMC los publica aparte")
    cnmc_cmd.add_argument(
        "--gestor", help="código del gestor, p. ej. R1-001; si se omite, las tres sin web"
    )
    cnmc_cmd.add_argument(
        "--solo-validar", action="store_true",
        help="solo contrasta, no carga nada en la base",
    )

    historico_cmd = sub.add_parser(
        "recuperar-historico", help="carga todos los periodos que la fuente aún publica"
    )
    historico_cmd.add_argument("--fuente", required=True)
    historico_cmd.add_argument(
        "--rehacer", action="store_true",
        help="recarga periodos ya cargados; úsalo para enriquecer el histórico con "
             "campos nuevos, nunca a la ligera",
    )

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

        if args.comando == "ingerir":
            from grid_core.comandos.ingerir import ingerir_fuente
            from grid_core.ingesta.fuentes import FUENTES

            codigos = list(FUENTES) if args.todas else [args.fuente]
            if not codigos or codigos == [None]:
                print("Indica --fuente o --todas")
                return 1
            for codigo in codigos:
                for resumen in ingerir_fuente(conn, codigo, args.periodo):
                    print(
                        f"{resumen.fuente} {resumen.periodo} {resumen.servicio}: "
                        f"{resumen.estado} · {resumen.subestaciones} subestaciones, "
                        f"{resumen.capacidades} capacidades"
                    )
                    for incidencia in resumen.incidencias or []:
                        print(f"    aviso: {incidencia}")
            return 0

        if args.comando == "mensual":
            from grid_core.comandos.mensual import ciclo_mensual, redactar_boletin

            boletin = ciclo_mensual(conn, periodo=args.periodo, umbral_mw=args.umbral)
            print(redactar_boletin(boletin))
            return 0

        if args.comando == "transporte":
            from grid_core.comandos.transporte import (
                ingerir_transporte,
                periodos_publicados,
                recuperar_historico_transporte,
            )

            if args.desde:
                resumenes = recuperar_historico_transporte(
                    conn, desde=args.desde, rehacer=args.rehacer
                )
            else:
                periodo = args.periodo or max(periodos_publicados())
                resumenes = [ingerir_transporte(conn, periodo, rehacer=args.rehacer)]

            for r in resumenes:
                print(f"REE {r.periodo}: {r.estado} · {r.nudos} nudos, "
                      f"{r.capacidades} registros de capacidad")
                if r.detalle:
                    print(f"    {r.detalle}")
            return 0

        if args.comando == "cnmc":
            from grid_core.comandos.cnmc import procesar_cnmc

            for resumen in procesar_cnmc(conn, gestor=args.gestor, solo_validar=args.solo_validar,
                                     servicio=args.servicio):
                print(
                    f"{resumen.gestor} {resumen.periodo or '?'}: {resumen.estado} · "
                    f"{resumen.cargadas} cargadas, acuerdo {resumen.acuerdo:.1f}% "
                    f"({resumen.comparados} comparados)"
                )
                if resumen.por_metodo:
                    print(f"    por método: {resumen.por_metodo}")
            return 0

        if args.comando == "recuperar-historico":
            from grid_core.comandos.ingerir import recuperar_historico

            for resumen in recuperar_historico(conn, args.fuente, rehacer=args.rehacer):
                print(
                    f"{resumen.fuente} {resumen.periodo} {resumen.servicio}: "
                    f"{resumen.estado} · {resumen.capacidades} capacidades"
                )
            return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
