"""Escritura y lectura de entidades en PostGIS."""

from collections.abc import Iterable

from grid_core.dominio import (
    Capacidad,
    CapacidadRdt,
    MargenCriterioRdt,
    NudoRdt,
    Subestacion,
    ZonaRdt,
)

SQL_NUDO = """
INSERT INTO red.nudo_rdt (id, nombre, tension_kv, ccaa, nudo_cero, limitado_scc,
                          coord_origen, coord_muestras, carga_id, geom)
VALUES (%(id)s, %(nombre)s, %(tension_kv)s, %(ccaa)s, %(nudo_cero)s, %(limitado_scc)s,
        %(coord_origen)s, %(coord_muestras)s, %(carga_id)s,
        CASE WHEN %(lon)s::double precision IS NULL OR %(lat)s::double precision IS NULL THEN NULL
             ELSE ST_SetSRID(ST_MakePoint(%(lon)s::double precision, %(lat)s::double precision), 4326) END)
ON CONFLICT (id) DO UPDATE SET
    nombre = EXCLUDED.nombre,
    tension_kv = EXCLUDED.tension_kv,
    ccaa = EXCLUDED.ccaa,
    nudo_cero = EXCLUDED.nudo_cero,
    limitado_scc = EXCLUDED.limitado_scc,
    geom = COALESCE(EXCLUDED.geom, red.nudo_rdt.geom),
    -- La procedencia acompaña a la coordenada: si se conserva la vieja, se conserva la
    -- suya. Quedarse con el origen nuevo sobre el punto viejo sería mentir sobre el dato.
    coord_origen = CASE WHEN EXCLUDED.geom IS NULL THEN red.nudo_rdt.coord_origen
                        ELSE EXCLUDED.coord_origen END,
    coord_muestras = CASE WHEN EXCLUDED.geom IS NULL THEN red.nudo_rdt.coord_muestras
                          ELSE EXCLUDED.coord_muestras END,
    carga_id = COALESCE(EXCLUDED.carga_id, red.nudo_rdt.carga_id)
"""

SQL_SUBESTACION = """
INSERT INTO red.subestacion (id, distribuidora, codigo, nombre, tension_kv,
                             municipio, provincia, ccaa, nudo_rdt_id,
                             nudo_rdt_declarado, carga_id, geom)
VALUES (%(id)s, %(distribuidora)s, %(codigo)s, %(nombre)s, %(tension_kv)s,
        %(municipio)s, %(provincia)s, %(ccaa)s, %(nudo_rdt_id)s,
        %(nudo_rdt_declarado)s, %(carga_id)s,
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
    geom = COALESCE(EXCLUDED.geom, red.subestacion.geom),
    carga_id = COALESCE(EXCLUDED.carga_id, red.subestacion.carga_id)
"""


def guardar_nudos(conn, nudos: Iterable[NudoRdt], carga_id: int | None = None) -> int:
    filas = [{**n.model_dump(include={
        "id", "nombre", "tension_kv", "ccaa", "nudo_cero", "limitado_scc", "lat", "lon",
        "coord_origen", "coord_muestras",
    }), "carga_id": carga_id} for n in nudos]
    if not filas:
        return 0
    with conn.cursor() as cur:
        cur.executemany(SQL_NUDO, filas)
    conn.commit()
    return len(filas)


def guardar_subestaciones(
    conn, subestaciones: Iterable[Subestacion], carga_id: int | None = None
) -> int:
    filas = [{**s.model_dump(include={
        "id", "distribuidora", "codigo", "nombre", "tension_kv",
        "municipio", "provincia", "ccaa", "nudo_rdt_id", "nudo_rdt_declarado",
        "lat", "lon",
    }), "carga_id": carga_id} for s in subestaciones]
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
                           posicion, posicion_nombre,
                           disponible_mw, ocupada_mw, comprometida_mw, pendientes_mw,
                           posiciones_ocupadas, posiciones_libres, viabilidad_fisica,
                           estado_nudo, nudo_cero, limitado_scc, carga_id)
VALUES (%(entidad_id)s, %(entidad_tipo)s, %(periodo)s, %(servicio)s,
        %(posicion)s, %(posicion_nombre)s,
        %(disponible_mw)s, %(ocupada_mw)s, %(comprometida_mw)s, %(pendientes_mw)s,
        %(posiciones_ocupadas)s, %(posiciones_libres)s, %(viabilidad_fisica)s,
        %(estado_nudo)s, %(nudo_cero)s, %(limitado_scc)s, %(carga_id)s)
ON CONFLICT (entidad_id, entidad_tipo, periodo, servicio, posicion) DO UPDATE SET
    posicion_nombre = EXCLUDED.posicion_nombre,
    disponible_mw = EXCLUDED.disponible_mw,
    ocupada_mw = EXCLUDED.ocupada_mw,
    comprometida_mw = EXCLUDED.comprometida_mw,
    pendientes_mw = EXCLUDED.pendientes_mw,
    posiciones_ocupadas = EXCLUDED.posiciones_ocupadas,
    posiciones_libres = EXCLUDED.posiciones_libres,
    viabilidad_fisica = EXCLUDED.viabilidad_fisica,
    estado_nudo = EXCLUDED.estado_nudo,
    nudo_cero = EXCLUDED.nudo_cero,
    limitado_scc = EXCLUDED.limitado_scc,
    carga_id = EXCLUDED.carga_id
"""


def _comprobar_colisiones(conn, filas: list[dict]) -> None:
    """Impide reescribir capacidad ya cargada, mirando la clave real.

    La colisión se comprueba por (subestación, tipo, periodo, servicio), que es la clave
    primaria, y NO por el periodo suelto. Dos distribuidoras publicando el mismo mes son
    subestaciones distintas y no chocan; generación y demanda tampoco. Comprobarlo por
    periodo obligaba a desactivar la protección en la ingesta normal, que es justo donde
    más falta hace.
    """
    grupos: dict[tuple[str, str, str], list[str]] = {}
    for fila in filas:
        clave = (fila["entidad_tipo"], fila["periodo"], fila["servicio"])
        grupos.setdefault(clave, []).append(fila["entidad_id"])

    for (tipo, periodo, servicio), entidades in grupos.items():
        with conn.cursor() as cur:
            cur.execute(
                "SELECT count(*) FROM red.capacidad "
                "WHERE entidad_tipo = %s AND periodo = %s AND servicio = %s "
                "AND entidad_id = ANY(%s)",
                (tipo, periodo, servicio, entidades),
            )
            cuantas = cur.fetchone()[0]

        if cuantas:
            raise PeriodoYaCargado(
                f"{cuantas} registros de {periodo} ({servicio}, {tipo}) ya están cargados. "
                "El histórico es inmutable. Usa rehacer=True si de verdad quieres reescribirlo."
            )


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
        _comprobar_colisiones(conn, filas)
    else:
        _vaciar_antes_de_rehacer(conn, filas)

    with conn.cursor() as cur:
        cur.executemany(SQL_CAPACIDAD, filas)
    conn.commit()
    return len(filas)


def _vaciar_antes_de_rehacer(conn, filas: list[dict]) -> None:
    """Rehacer es sustituir, no añadir encima.

    El upsert por sí solo no basta desde que la posición forma parte de la clave: una
    fila cargada antes de que existiera la posición tiene la cadena vacía, así que la
    fila nueva no choca con ella y las dos sobreviven. Rehaciendo i-DE, diciembre de
    2025 se quedó con 5.982 registros donde debía tener 2.991.
    """
    afectados: dict[tuple[str, str, str], set[str]] = {}
    for fila in filas:
        clave = (fila["entidad_tipo"], fila["periodo"], fila["servicio"])
        afectados.setdefault(clave, set()).add(fila["entidad_id"])

    with conn.cursor() as cur:
        for (tipo, periodo, servicio), entidades in afectados.items():
            cur.execute(
                "DELETE FROM red.capacidad "
                "WHERE entidad_tipo = %s AND periodo = %s AND servicio = %s "
                "AND entidad_id = ANY(%s)",
                (tipo, periodo, servicio, list(entidades)),
            )


SQL_CAPACIDAD_RDT = """
INSERT INTO red.capacidad_rdt (nudo_id, periodo, servicio, margen_mges_mw, margen_mpe_mw,
                               limitante_mges, limitante_mpe, otorgada_mw, en_curso_mw,
                               libre_rdt_mges_mw, libre_rdt_mpe_mw,
                               libre_rdd_mges_mw, libre_rdd_mpe_mw, carga_id)
VALUES (%(nudo_id)s, %(periodo)s, %(servicio)s, %(margen_mges_mw)s, %(margen_mpe_mw)s,
        %(limitante_mges)s, %(limitante_mpe)s, %(otorgada_mw)s, %(en_curso_mw)s,
        %(libre_rdt_mges_mw)s, %(libre_rdt_mpe_mw)s,
        %(libre_rdd_mges_mw)s, %(libre_rdd_mpe_mw)s, %(carga_id)s)
ON CONFLICT (nudo_id, periodo, servicio) DO UPDATE SET
    margen_mges_mw = EXCLUDED.margen_mges_mw,
    margen_mpe_mw = EXCLUDED.margen_mpe_mw,
    limitante_mges = EXCLUDED.limitante_mges,
    limitante_mpe = EXCLUDED.limitante_mpe,
    otorgada_mw = EXCLUDED.otorgada_mw,
    en_curso_mw = EXCLUDED.en_curso_mw,
    libre_rdt_mges_mw = EXCLUDED.libre_rdt_mges_mw,
    libre_rdt_mpe_mw = EXCLUDED.libre_rdt_mpe_mw,
    libre_rdd_mges_mw = EXCLUDED.libre_rdd_mges_mw,
    libre_rdd_mpe_mw = EXCLUDED.libre_rdd_mpe_mw,
    carga_id = EXCLUDED.carga_id
"""

SQL_MARGEN_CRITERIO_RDT = """
INSERT INTO red.margen_criterio_rdt (nudo_id, periodo, wscr_mw, estatico_generacion_mw,
                                     estatico_almacenamiento_mw, dinamico_mw, carga_id)
VALUES (%(nudo_id)s, %(periodo)s, %(wscr_mw)s, %(estatico_generacion_mw)s,
        %(estatico_almacenamiento_mw)s, %(dinamico_mw)s, %(carga_id)s)
ON CONFLICT (nudo_id, periodo) DO UPDATE SET
    wscr_mw = EXCLUDED.wscr_mw,
    estatico_generacion_mw = EXCLUDED.estatico_generacion_mw,
    estatico_almacenamiento_mw = EXCLUDED.estatico_almacenamiento_mw,
    dinamico_mw = EXCLUDED.dinamico_mw,
    carga_id = COALESCE(EXCLUDED.carga_id, red.margen_criterio_rdt.carga_id)
"""


def _nudos_existentes(conn) -> set[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM red.nudo_rdt")
        return {fila[0] for fila in cur.fetchall()}


def _comprobar_colisiones_rdt(conn, filas: list[dict]) -> None:
    """La misma garantía que en la red de distribución, por (nudo, periodo, servicio).

    Que el histórico de distribución estuviera protegido y el de transporte no era peor
    que no proteger ninguno: generaba confianza falsa.
    """
    grupos: dict[tuple[str, str], list[str]] = {}
    for fila in filas:
        grupos.setdefault((fila["periodo"], fila["servicio"]), []).append(fila["nudo_id"])

    for (periodo, servicio), nudos in grupos.items():
        with conn.cursor() as cur:
            cur.execute(
                "SELECT count(*) FROM red.capacidad_rdt "
                "WHERE periodo = %s AND servicio = %s AND nudo_id = ANY(%s)",
                (periodo, servicio, nudos),
            )
            cuantas = cur.fetchone()[0]

        if cuantas:
            raise PeriodoYaCargado(
                f"{cuantas} nudos de transporte de {periodo} ({servicio}) ya están "
                "cargados. El histórico es inmutable. Usa rehacer=True si de verdad "
                "quieres reescribirlo."
            )


def guardar_capacidad_rdt(
    conn,
    capacidades: Iterable[CapacidadRdt],
    carga_id: int | None = None,
    rehacer: bool = False,
) -> int:
    """Guarda la capacidad de transporte. Los nudos deben guardarse antes.

    Si algún nudo de la capacidad no existe como nudo (esquemas de REE cambian, o
    llega un fixture parcial), se salta en vez de reventar por la clave ajena: igual
    que se hace con las subestaciones huérfanas.
    """
    conocidos = _nudos_existentes(conn)
    filas = [
        {**c.model_dump(), "carga_id": carga_id}
        for c in capacidades
        if c.nudo_id in conocidos
    ]
    if not filas:
        return 0

    if not rehacer:
        _comprobar_colisiones_rdt(conn, filas)

    with conn.cursor() as cur:
        cur.executemany(SQL_CAPACIDAD_RDT, filas)
    conn.commit()
    return len(filas)


def guardar_criterios_rdt(
    conn, criterios: Iterable[MargenCriterioRdt], carga_id: int | None = None
) -> int:
    """Guarda los márgenes por criterio técnico. Mismo cuidado que `guardar_capacidad_rdt`."""
    conocidos = _nudos_existentes(conn)
    filas = [{**c.model_dump(), "carga_id": carga_id}
             for c in criterios if c.nudo_id in conocidos]
    if not filas:
        return 0
    with conn.cursor() as cur:
        cur.executemany(SQL_MARGEN_CRITERIO_RDT, filas)
    conn.commit()
    return len(filas)


SQL_ZONA_RDT = """
INSERT INTO red.zona_rdt (id, periodo, criterio, capacidad_mw, margen_mw, carga_id)
VALUES (%(id)s, %(periodo)s, %(criterio)s, %(capacidad_mw)s, %(margen_mw)s, %(carga_id)s)
ON CONFLICT (id, periodo) DO UPDATE SET
    criterio = EXCLUDED.criterio,
    capacidad_mw = EXCLUDED.capacidad_mw,
    margen_mw = EXCLUDED.margen_mw,
    carga_id = COALESCE(EXCLUDED.carga_id, red.zona_rdt.carga_id)
"""

SQL_NUDO_ZONA = """
INSERT INTO red.nudo_zona (nudo_id, zona_id, periodo)
VALUES (%(nudo_id)s, %(zona_id)s, %(periodo)s)
ON CONFLICT (nudo_id, zona_id, periodo) DO NOTHING
"""


def guardar_zonas(conn, zonas: Iterable[ZonaRdt], carga_id: int | None = None) -> int:
    """Guarda las zonas de capacidad compartida y la pertenencia de cada nudo.

    `nudo_zona` NO tiene clave ajena a `red.nudo_rdt` a propósito (ver esquema.sql): la
    lista de nudos de una zona puede nombrar nudos con grafías que no casen exactamente
    con las de la ficha de capacidad, y se prefiere guardar la pertenencia igualmente a
    perderla. Guardar dos veces la misma zona no duplica pertenencias por el
    `ON CONFLICT DO NOTHING` sobre la clave (nudo_id, zona_id, periodo).
    """
    zonas = list(zonas)
    if not zonas:
        return 0

    filas_zona = [
        {"id": z.id, "periodo": z.periodo, "criterio": z.criterio,
         "capacidad_mw": z.capacidad_mw, "margen_mw": z.margen_mw,
         "carga_id": carga_id}
        for z in zonas
    ]
    filas_pertenencia = [
        {"nudo_id": nudo, "zona_id": z.id, "periodo": z.periodo}
        for z in zonas
        for nudo in z.nudos
    ]

    with conn.cursor() as cur:
        cur.executemany(SQL_ZONA_RDT, filas_zona)
        if filas_pertenencia:
            cur.executemany(SQL_NUDO_ZONA, filas_pertenencia)
    conn.commit()
    return len(filas_zona)
