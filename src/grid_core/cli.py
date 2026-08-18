"""Interfaz de línea de comandos de grid-core."""

import argparse
import os
import sys
from pathlib import Path

from grid_core.calidad.boletin import emitir_boletin
from grid_core.analisis.dictamen import dictamen_de
from grid_core.comandos.dictaminar import (
    dictaminar_nudos, formatear_dictamen, formatear_nudos,
)
from grid_core.comandos.catastro import cargar_espana, cargar_provincia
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

    dictamen_cmd = sub.add_parser(
        "dictamen", help="qué dice la ley de un proyecto concreto, con sus normas"
    )
    dictamen_cmd.add_argument("--comunidad", required=True)
    dictamen_cmd.add_argument("--tecnologia", required=True, help="FV, EOL, BESS, BESS_HIB")
    dictamen_cmd.add_argument("--potencia", type=float, required=True, help="en MW")
    dictamen_cmd.add_argument("--tension", type=float, required=True, help="en kV")

    buscar_cmd = sub.add_parser(
        "buscar", help="nudos con margen que cumplen tus criterios, con su dictamen"
    )
    buscar_cmd.add_argument("--tecnologia", required=True)
    buscar_cmd.add_argument("--potencia", type=float, required=True, help="en MW")
    buscar_cmd.add_argument("--comunidad", help="limita la búsqueda a una comunidad")
    buscar_cmd.add_argument("--min-margen", type=float, default=0.0,
                            help="margen mínimo del nudo en MW")
    buscar_cmd.add_argument("--sin-alertas", action="store_true",
                            help="solo los nudos sin nada que comprobar sobre el terreno")
    buscar_cmd.add_argument("--limite", type=int, default=20)

    catastro_cmd = sub.add_parser(
        "catastro", help="carga edificios y cubiertas de una provincia"
    )
    catastro_cmd.add_argument("--provincia", help="código de 2 dígitos")
    catastro_cmd.add_argument("--todas", action="store_true",
                              help="toda España; reanudable, tarda más de un día")
    catastro_cmd.add_argument("--desde", help="reanudar desde este código de provincia")
    catastro_cmd.add_argument("--limite", type=int, help="solo los N primeros municipios")
    catastro_cmd.add_argument("--rehacer", action="store_true",
                              help="vuelve a pedir los municipios ya cargados")

    return parser


def _nudos_con_margen(conn, min_margen: float, comunidad: str | None) -> list:
    """Los nudos de transporte con margen de generación en el último periodo."""
    sql = """
        WITH ultimo AS (SELECT max(periodo) AS p FROM red.capacidad_rdt)
        SELECT n.id, n.nombre, n.ccaa, n.tension_kv, c.margen_mges_mw
        FROM red.nudo_rdt n
        JOIN red.capacidad_rdt c ON c.nudo_id = n.id
        JOIN ultimo ON c.periodo = ultimo.p
        WHERE c.margen_mges_mw > %s
          AND n.ccaa IS NOT NULL AND n.tension_kv IS NOT NULL
    """
    parametros = [min_margen]
    if comunidad:
        sql += " AND n.ccaa = %s"
        parametros.append(comunidad)

    with conn.cursor() as cur:
        cur.execute(sql, parametros)
        return [
            {"id": i, "nombre": nombre, "comunidad": ccaa,
             "tension_kv": float(kv), "margen_mw": float(margen)}
            for i, nombre, ccaa, kv, margen in cur.fetchall()
        ]


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)

    with conectar(args.dsn) as conn:
        aplicar_esquema(conn)

        if args.comando == "migrar":
            resumen = migrar(conn, Path(args.master), rehacer=args.rehacer)
            print(f"{resumen.subestaciones} subestaciones, {resumen.nudos} nudos, "
                  f"{resumen.capacidades} registros de capacidad, "
                  f"{resumen.capacidades_rdt} registros de capacidad de transporte (RDT)")
            if resumen.coordenadas_sin_reparar:
                print(f"AVISO: {resumen.coordenadas_sin_reparar} subestaciones se quedan "
                      "SIN coordenadas porque su huso UTM es desconocido. No estaran en "
                      "el mapa; su ausencia no significa que no existan.")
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

        if args.comando == "catastro":
            if not args.todas and not args.provincia:
                print("Indica --provincia NN o --todas")
                return 2
            if args.todas:
                resumen = cargar_espana(conn, rehacer=args.rehacer,
                                        desde_provincia=args.desde)
            else:
                resumen = cargar_provincia(
                    conn, args.provincia, rehacer=args.rehacer, limite=args.limite,
                )
            print(f"{resumen.municipios} municipios cargados, {resumen.saltados} saltados")
            print(f"{resumen.edificios:,} edificios, {resumen.industriales:,} industriales")
            if resumen.fallidos:
                print(f"FALLIDOS ({len(resumen.fallidos)}): no estan cargados y su ausencia "
                      "no significa que no existan edificios ahi")
                for f in resumen.fallidos[:10]:
                    print(f"   {f}")
            return 0

        if args.comando == "dictamen":
            print(formatear_dictamen(dictamen_de(
                comunidad=args.comunidad, tecnologia=args.tecnologia,
                potencia_mw=args.potencia, tension_kv=args.tension,
            )))
            return 0

        if args.comando == "buscar":
            nudos = _nudos_con_margen(conn, args.min_margen, args.comunidad)
            print(formatear_nudos(
                dictaminar_nudos(nudos, args.tecnologia, args.potencia),
                limite=args.limite, solo_limpios=args.sin_alertas,
            ))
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
