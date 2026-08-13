"""Escritura y lectura de entidades en PostGIS."""

from collections.abc import Iterable

from grid_core.dominio import Capacidad, NudoRdt, Subestacion

SQL_NUDO = """
INSERT INTO red.nudo_rdt (id, nombre, tension_kv, ccaa, nudo_cero, limitado_scc, geom)
VALUES (%(id)s, %(nombre)s, %(tension_kv)s, %(ccaa)s, %(nudo_cero)s, %(limitado_scc)s,
        CASE WHEN %(lon)s::double precision IS NULL OR %(lat)s::double precision IS NULL THEN NULL
             ELSE ST_SetSRID(ST_MakePoint(%(lon)s::double precision, %(lat)s::double precision), 4326) END)
ON CONFLICT (id) DO UPDATE SET
    nombre = EXCLUDED.nombre,
    tension_kv = EXCLUDED.tension_kv,
    ccaa = EXCLUDED.ccaa,
    nudo_cero = EXCLUDED.nudo_cero,
    limitado_scc = EXCLUDED.limitado_scc,
    geom = COALESCE(EXCLUDED.geom, red.nudo_rdt.geom)
"""

SQL_SUBESTACION = """
INSERT INTO red.subestacion (id, distribuidora, codigo, nombre, tension_kv,
                             municipio, provincia, ccaa, nudo_rdt_id,
                             nudo_rdt_declarado, geom)
VALUES (%(id)s, %(distribuidora)s, %(codigo)s, %(nombre)s, %(tension_kv)s,
        %(municipio)s, %(provincia)s, %(ccaa)s, %(nudo_rdt_id)s,
        %(nudo_rdt_declarado)s,
        CASE WHEN %(lon)s::double precision IS NULL OR %(lat)s::double precision IS NULL THEN NULL
             ELSE ST_SetSRID(ST_MakePoint(%(lon)s::double precision, %(lat)s::double precision), 4326) END)
ON CONFLICT (id) DO UPDATE SET
    distribuidora = EXCLUDED.distribuidora,
    codigo = EXCLUDED.codigo,
    nombre = EXCLUDED.nombre,
    tension_kv = EXCLUDED.tension_kv,
    municipio = EXCLUDED.municipio,
    provincia = EXCLUDED.provincia,
    ccaa = COALESCE(EXCLUDED.ccaa, red.subestacion.ccaa),
    nudo_rdt_id = EXCLUDED.nudo_rdt_id,
    nudo_rdt_declarado = EXCLUDED.nudo_rdt_declarado,
    geom = COALESCE(EXCLUDED.geom, red.subestacion.geom)
"""


def guardar_nudos(conn, nudos: Iterable[NudoRdt]) -> int:
    filas = [n.model_dump(include={
        "id", "nombre", "tension_kv", "ccaa", "nudo_cero", "limitado_scc", "lat", "lon",
    }) for n in nudos]
    if not filas:
        return 0
    with conn.cursor() as cur:
        cur.executemany(SQL_NUDO, filas)
    conn.commit()
    return len(filas)


def guardar_subestaciones(conn, subestaciones: Iterable[Subestacion]) -> int:
    filas = [s.model_dump(include={
        "id", "distribuidora", "codigo", "nombre", "tension_kv",
        "municipio", "provincia", "ccaa", "nudo_rdt_id", "nudo_rdt_declarado",
        "lat", "lon",
    }) for s in subestaciones]
    if not filas:
        return 0
    with conn.cursor() as cur:
        cur.executemany(SQL_SUBESTACION, filas)
    conn.commit()
    return len(filas)


def contar_subestaciones(conn) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion")
        return cur.fetchone()[0]


class PeriodoYaCargado(RuntimeError):
    """El histórico es inmutable: un periodo cargado no se reescribe por accidente."""


SQL_CAPACIDAD = """
INSERT INTO red.capacidad (entidad_id, entidad_tipo, periodo, servicio,
                           disponible_mw, ocupada_mw, comprometida_mw, pendientes_mw, carga_id)
VALUES (%(entidad_id)s, %(entidad_tipo)s, %(periodo)s, %(servicio)s,
        %(disponible_mw)s, %(ocupada_mw)s, %(comprometida_mw)s, %(pendientes_mw)s, %(carga_id)s)
ON CONFLICT (entidad_id, entidad_tipo, periodo, servicio) DO UPDATE SET
    disponible_mw = EXCLUDED.disponible_mw,
    ocupada_mw = EXCLUDED.ocupada_mw,
    comprometida_mw = EXCLUDED.comprometida_mw,
    pendientes_mw = EXCLUDED.pendientes_mw,
    carga_id = EXCLUDED.carga_id
"""


def periodos_disponibles(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT periodo FROM red.capacidad ORDER BY periodo")
        return [fila[0] for fila in cur.fetchall()]


def guardar_capacidad(
    conn,
    capacidades: Iterable[Capacidad],
    carga_id: int | None = None,
    rehacer: bool = False,
) -> int:
    filas = [
        {**c.model_dump(), "carga_id": carga_id}
        for c in capacidades
    ]
    if not filas:
        return 0

    if not rehacer:
        ya = set(periodos_disponibles(conn))
        nuevos = {f["periodo"] for f in filas}
        chocan = sorted(ya & nuevos)
        if chocan:
            raise PeriodoYaCargado(
                f"El periodo {', '.join(chocan)} ya está cargado. "
                "El histórico es inmutable. Usa rehacer=True si de verdad quieres reescribirlo."
            )

    with conn.cursor() as cur:
        cur.executemany(SQL_CAPACIDAD, filas)
    conn.commit()
    return len(filas)
