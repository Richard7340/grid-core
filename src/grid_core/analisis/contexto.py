"""Qué sabe el sistema entero de un punto del mapa.

Esta es la consulta que hará la plataforma cada vez que alguien pinche en un sitio, y la
razón de haber metido todo en la misma base: la red, la normativa, los códigos de red y
las capas territoriales se cruzan en SQL sobre unas coordenadas.

Dos exigencias de honestidad que condicionan lo que devuelve:

- **Dice qué NO se ha mirado.** Si no hay capas territoriales cargadas de esa zona, lo
  dice. Presentar el silencio como si fuera «no hay restricciones» sería el error más caro
  que puede cometer un sistema como este: alguien compraría suelo por un hueco de datos.

- **No elige por el usuario.** Se devuelven varios nudos con su distancia real en vez del
  «mejor», porque el mejor depende de cosas que el sistema no sabe: quién es el
  propietario, qué acuerdos hay, cuánto corre prisa.
"""

from dataclasses import dataclass, field

from grid_core.analisis.dictamen import dictamen_de
from grid_core.db import conectar

# Radio por defecto para mirar alrededor. 30 km es el orden de magnitud en el que una línea
# de evacuación deja de ser un detalle y pasa a ser el proyecto.
RADIO_POR_DEFECTO_KM = 30.0

def _aviso_de_nudos(alcanzables: int, total: int, con_geom: int) -> str:
    """Hasta dónde llega hoy el mapa de la red, contado de la base y no escrito a mano.

    Este texto llevaba «el enlace solo cubre 162 de 950» fijo en el código. Dejó de ser
    cierto en cuanto se fundieron los nudos de las dos instalaciones, y siguió saliendo con
    el mismo aplomo. Una cifra concreta y equivocada es peor que no dar ninguna: nadie
    sospecha de un número, precisamente porque parece medido.
    """
    if not total:
        return (
            "No hay ningún nudo de transporte cargado: este mapa no puede alcanzar nada "
            "todavía. Ausencia de nudos aquí significa base vacía, no red vacía."
        )

    aviso = (
        f"Los nudos de transporte casi no traen coordenadas propias ({con_geom} de {total} "
        f"la tienen): se localizan a través de las subestaciones enlazadas, y ese enlace "
        f"alcanza hoy {alcanzables} de {total}. Lo que no aparece en el mapa puede existir "
        f"igualmente."
    )
    return aviso

AVISO_SIN_CAPAS = (
    "No se han consultado capas territoriales en esta zona: no hay ninguna cargada que la "
    "cubra. Esto NO significa que no haya restricciones, significa que no se ha mirado."
)


@dataclass
class Contexto:
    """Todo lo que el sistema sabe de unas coordenadas."""

    lat: float
    lon: float
    radio_km: float
    comunidad: str | None = None
    nudos: list = field(default_factory=list)
    capas_consultadas: int = 0
    capas_que_tocan: list = field(default_factory=list)
    dictamen: object | None = None
    aviso: str = ""

    @property
    def margen_total_mw(self) -> float:
        """Margen sumado de los nudos del entorno. Techo teórico, no disponible real."""
        return sum(n["margen_mw"] for n in self.nudos)


def _validar(lat: float, lon: float) -> None:
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError(
            f"coordenadas imposibles: ({lat}, {lon}). Devolver un contexto vacío ocultaría "
            f"un error de quien llama."
        )


def _nudos_cercanos(cur, lat: float, lon: float, radio_km: float) -> list:
    """Los nudos alcanzables desde este punto, ordenados por distancia real.

    Se buscan a través de las SUBESTACIONES, no de los nudos, y la razón es un hueco de
    datos que conviene tener presente: muchos nudos de transporte no traen coordenadas
    propias y se localizan a través de las subestaciones enlazadas, así que el mapa
    alcanza hoy a una parte de la red, no a toda. Las cifras exactas de cobertura las
    cuenta el aviso en tiempo de ejecución (ver `_aviso_cobertura_nudos`), para que no
    envejezcan escritas aquí.

    La distancia se mide en geografía, no en grados: un grado de longitud en España son
    unos 80 km y uno de latitud 111, así que medir en grados daría un radio ovalado.
    """
    cur.execute(
        """
        WITH ultimo AS (SELECT max(periodo) AS p FROM red.capacidad_rdt),
        punto AS (SELECT ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography AS g)
        SELECT DISTINCT ON (n.id)
               n.nombre, n.ccaa, n.tension_kv,
               coalesce(cg.margen_mges_mw, 0) AS margen_gen,
               coalesce(ca.margen_mges_mw, 0) AS margen_alm,
               ST_Distance(s.geom::geography, punto.g) / 1000.0 AS km,
               s.nombre
        FROM red.subestacion s
        CROSS JOIN punto
        JOIN red.nudo_rdt n
          ON (s.nudo_rdt_id = n.id
              OR upper(trim(s.nudo_rdt_declarado)) = upper(trim(n.nombre)))
        -- Un nudo tiene DOS filas de capacidad por periodo, una para generación y otra
        -- para almacenamiento, con márgenes distintos. Se traen las dos por separado: sin
        -- filtrar por servicio, el DISTINCT ON elegía una al azar (misma subestación,
        -- misma distancia, no hay con qué desempatar) y podía devolver el margen del
        -- servicio equivocado sin decirlo, en un tercio de los nudos.
        LEFT JOIN red.capacidad_rdt cg
               ON cg.nudo_id = n.id AND cg.periodo = (SELECT p FROM ultimo)
              AND cg.servicio = 'generacion'
        LEFT JOIN red.capacidad_rdt ca
               ON ca.nudo_id = n.id AND ca.periodo = (SELECT p FROM ultimo)
              AND ca.servicio = 'almacenamiento'
        WHERE s.geom IS NOT NULL
          AND ST_DWithin(s.geom::geography, punto.g, %s)
        ORDER BY n.id, km
        """,
        (lon, lat, radio_km * 1000.0),
    )
    nudos = [
        {
            "nombre": nombre,
            "comunidad": ccaa,
            "tension_kv": float(kv) if kv is not None else None,
            # Los dos márgenes, explícitos, porque son cosas distintas: uno es cuánta
            # generación admite el nudo, el otro cuánto almacenamiento. Confundirlos mueve
            # la decisión de un proyecto.
            "margen_generacion_mw": float(margen_gen),
            "margen_almacenamiento_mw": float(margen_alm),
            # `margen_mw` se mantiene por compatibilidad y ES el de generación, que es el
            # caso de una renovable que evacúa. Quien mire almacenamiento tiene su campo.
            "margen_mw": float(margen_gen),
            "distancia_km": round(float(km), 2),
            # La coordenada es la de la subestación que lo materializa, no la del nudo:
            # el nudo es un concepto de red y no tiene punto propio en nuestros datos.
            "localizado_por": subestacion,
        }
        for nombre, ccaa, kv, margen_gen, margen_alm, km, subestacion in cur.fetchall()
    ]
    return sorted(nudos, key=lambda n: n["distancia_km"])[:25]


def _cobertura_de_nudos(cur) -> tuple[int, int, int]:
    """Cuántos nudos alcanza el mapa, cuántos hay y cuántos tienen coordenada propia.

    Los alcanzables se cuentan con el MISMO enlace que usa `_nudos_cercanos`, incluido el
    emparejamiento por nombre declarado. Contarlo de otra manera daría un aviso que no
    describe la consulta que lo acompaña, que es la forma más fina de mentir.
    """
    cur.execute(
        """
        SELECT count(*),
               count(*) FILTER (WHERE n.geom IS NOT NULL),
               count(*) FILTER (WHERE EXISTS (
                   SELECT 1 FROM red.subestacion s
                   WHERE s.geom IS NOT NULL
                     AND (s.nudo_rdt_id = n.id
                          OR upper(trim(s.nudo_rdt_declarado)) = upper(trim(n.nombre)))
               ))
        FROM red.nudo_rdt n
        """
    )
    total, con_geom, alcanzables = cur.fetchone()
    return alcanzables, total, con_geom


def _capas_que_tocan(cur, lat: float, lon: float) -> list:
    """Qué capas territoriales cargadas contienen este punto."""
    cur.execute(
        """
        SELECT capa, nombre
        FROM capas.geometria
        WHERE ST_Contains(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
        LIMIT 50
        """,
        (lon, lat),
    )
    return [{"capa": capa, "nombre": nombre} for capa, nombre in cur.fetchall()]


def contexto_de(
    lat: float,
    lon: float,
    radio_km: float = RADIO_POR_DEFECTO_KM,
    tecnologia: str | None = None,
    potencia_mw: float | None = None,
    conn=None,
) -> Contexto:
    """Todo lo que el sistema sabe de este punto.

    Si se dice qué proyecto se quiere hacer (tecnología y potencia), añade el dictamen
    jurídico completo. Si no, devuelve solo el contexto: mirar qué hay en un sitio no
    exige haber decidido aún qué construir.
    """
    _validar(lat, lon)

    propia = conn is None
    conexion = conectar() if propia else None
    conn = conexion.__enter__() if propia else conn
    try:
        with conn.cursor() as cur:
            nudos = _nudos_cercanos(cur, lat, lon, radio_km)
            capas = _capas_que_tocan(cur, lat, lon)

            cur.execute("SELECT count(*) FROM capas.geometria")
            capas_cargadas = cur.fetchone()[0]

            alcanzables, total_nudos, nudos_con_geom = _cobertura_de_nudos(cur)
    finally:
        if propia:
            conexion.__exit__(None, None, None)

    # La comunidad se deduce del nudo más cercano que la traiga. No es exacto (un punto
    # puede estar en otra comunidad que su nudo más próximo), pero es honesto mientras no
    # haya capa de límites administrativos cargada, y así queda dicho.
    comunidad = next((n["comunidad"] for n in nudos if n["comunidad"]), None)

    dictamen = None
    if comunidad and tecnologia and potencia_mw:
        tension = next((n["tension_kv"] for n in nudos if n["tension_kv"]), None)
        if tension:
            try:
                dictamen = dictamen_de(
                    comunidad=comunidad, tecnologia=tecnologia,
                    potencia_mw=potencia_mw, tension_kv=tension,
                )
            except (KeyError, ValueError):
                dictamen = None

    avisos = []
    if capas_cargadas == 0:
        avisos.append(AVISO_SIN_CAPAS)
    elif not capas:
        avisos.append(
            f"Ninguna de las {capas_cargadas} geometrías cargadas contiene este punto. "
            f"Comprueba si la cobertura de las capas alcanza esta zona antes de leerlo "
            f"como ausencia de restricciones."
        )
    avisos.append(_aviso_de_nudos(alcanzables, total_nudos, nudos_con_geom))
    if comunidad:
        avisos.append(
            "La comunidad se ha deducido del nudo más cercano, no de una capa de límites "
            "administrativos: cerca de una frontera puede no ser la correcta."
        )

    return Contexto(
        lat=lat, lon=lon, radio_km=radio_km,
        comunidad=comunidad,
        nudos=nudos,
        capas_consultadas=len(capas),
        capas_que_tocan=capas,
        dictamen=dictamen,
        aviso=" ".join(avisos),
    )
