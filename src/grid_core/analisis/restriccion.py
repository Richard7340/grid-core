"""Precalcula cuánta superficie de cada edificio cae en zona protegida.

Se hace en un paso aparte y no al vuelo por una razón medida: calcularlo en cada consulta,
con un ST_Union de las capas que intersectan cada edificio, tardaba SEIS MINUTOS en una
sola provincia. En toda España serían más de cinco horas, y en una plataforma interactiva
eso no es lento: es inviable.

Precalcular tiene un riesgo evidente, y por eso se guarda contra cuántas capas se hizo el
cálculo. Si mañana se descargan más capas, ese número delata que el resultado está viejo.
Sin él, un dato obsoleto sería indistinguible de uno recién calculado, que es exactamente
el tipo de silencio que este proyecto lleva toda la sesión persiguiendo.
"""

from dataclasses import dataclass


@dataclass
class ResumenRestriccion:
    municipios: int = 0
    edificios: int = 0
    capas: int = 0


@dataclass
class ResumenRecalculo:
    """Lo que se puso al día y lo que sigue viejo.

    `pendientes` importa tanto como `municipios`: un recálculo que se corta a la mitad y
    solo dice lo que hizo se lee como si hubiera terminado.
    """

    municipios: int = 0
    edificios: int = 0
    capas: int = 0
    pendientes: int = 0


def calcular_restriccion(conn, municipio: str | None = None) -> ResumenRestriccion:
    """Marca en cada edificio cuánta de su cubierta cae en zona protegida.

    Sin `municipio` recalcula todo. La operación es idempotente: se puede repetir cada vez
    que se descarguen capas nuevas, que es justo cuando hay que repetirla.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT count(DISTINCT capa) FROM capas.geometria")
        capas = cur.fetchone()[0]

        # Primero se pone a cero lo que se va a recalcular: un edificio que dejó de estar
        # protegido porque cambió una capa tiene que dejar de estarlo también aquí.
        filtro = "WHERE municipio = %s" if municipio else ""
        argumentos = (municipio,) if municipio else ()
        cur.execute(
            f"""
            UPDATE catastro.edificio SET
                restringida_m2 = 0,
                capas_al_calcular = %s,
                restriccion_calculada_en = now()
            {filtro}
            """,
            (capas, *argumentos),
        )

        # Y luego se suma el solape solo de los que de verdad tocan alguna capa. El índice
        # espacial hace que este UPDATE toque muy pocas filas, que es lo que lo salva.
        cur.execute(
            f"""
            WITH solape AS (
                SELECT e.referencia,
                       sum(ST_Area(ST_Intersection(e.geom, g.geom)::geography)) AS m2
                FROM catastro.edificio e
                JOIN capas.geometria g ON ST_Intersects(g.geom, e.geom)
                {"WHERE e.municipio = %s" if municipio else ""}
                GROUP BY e.referencia
            )
            UPDATE catastro.edificio e
            SET restringida_m2 = least(s.m2, e.cubierta_m2)
            FROM solape s
            WHERE s.referencia = e.referencia
            """,
            argumentos,
        )
        tocados = cur.rowcount

        cur.execute(
            f"SELECT count(DISTINCT municipio) FROM catastro.edificio "
            f"WHERE restringida_m2 IS NOT NULL {'AND municipio = %s' if municipio else ''}",
            argumentos,
        )
        municipios = cur.fetchone()[0]

    return ResumenRestriccion(municipios=municipios, edificios=tocados, capas=capas)


def municipios_desfasados(conn) -> list[str]:
    """Los municipios calculados contra menos capas de las que hay descargadas hoy.

    Su superficie implantable sale demasiado optimista: se restó lo que caía en las capas
    de entonces, no en las de ahora. Desde fuera el dato tiene el mismo aspecto que uno
    recién hecho, y por eso hace falta preguntarlo explícitamente.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT count(DISTINCT capa) FROM capas.geometria")
        capas = cur.fetchone()[0]
        cur.execute(
            """
            SELECT DISTINCT municipio
            FROM catastro.edificio
            WHERE capas_al_calcular < %s
            ORDER BY municipio
            """,
            (capas,),
        )
        return [m for (m,) in cur.fetchall()]


def recalcular_desfasados(conn, solo: list[str] | None = None, avisar=None):
    """Pone al día lo que quedó viejo, confirmando municipio a municipio.

    El commit por municipio no es un detalle de estilo: recalcular España entera tarda
    unos cuarenta minutos, y hacerlo en una sola transacción significaría que una
    interrupción tira los cuarenta minutos y que la carga de Catastro compite contra un
    bloqueo enorme mientras tanto. Así, lo hecho queda hecho.

    `solo` acota la lista, y una lista vacía no recalcula nada: sirve para preguntar
    cuánto falta sin ponerse a trabajar.
    """
    pendientes = municipios_desfasados(conn) if solo is None else list(solo)
    resumen = ResumenRecalculo(pendientes=len(pendientes))

    for hecho, municipio in enumerate(pendientes, start=1):
        parcial = calcular_restriccion(conn, municipio=municipio)
        conn.commit()
        resumen.municipios += 1
        resumen.edificios += parcial.edificios
        resumen.capas = parcial.capas
        resumen.pendientes = len(pendientes) - hecho
        if avisar:
            avisar(municipio, hecho, len(pendientes))

    if solo is not None and not solo:
        resumen.pendientes = len(municipios_desfasados(conn))

    return resumen
