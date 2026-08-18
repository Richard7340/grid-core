"""De cubierta a superficie realmente implantable: restar lo que está protegido.

Tener la huella de un edificio no basta para decidir nada. Lo que importa es la huella
MENOS lo que caiga dentro de una figura de protección, y ese resto es el dato que el motor
necesita para discriminar de verdad.

Hay una condición que gobierna todo el módulo y que no se puede maquillar: **el resultado
vale lo que valgan las capas cargadas**. Hoy hay UNA descargada de las 10.097 catalogadas.
Decir «superficie implantable» a secas sería una promesa que el sistema no puede sostener,
así que cada respuesta lleva contra qué se ha cruzado y cuánto queda por cruzar.

Es la misma regla que rige el resto del proyecto: un dato que no tenemos no se presenta
como si lo tuviéramos, y el silencio nunca significa «no hay restricciones».
"""

from dataclasses import dataclass

from grid_core.db import conectar


@dataclass
class SuperficieImplantable:
    """Cuánta superficie queda tras restar lo protegido, y con cuánta confianza."""

    municipio: str
    uso: str
    edificios: int
    bruta_m2: float
    # Lo que cae dentro de alguna capa de protección de las CARGADAS. No es todo lo
    # protegido: es todo lo protegido que sabemos mirar hoy.
    restringida_m2: float
    capas_cruzadas: int
    capas_catalogadas: int
    aviso: str = ""

    @property
    def neta_m2(self) -> float:
        return max(0.0, self.bruta_m2 - self.restringida_m2)

    @property
    def neta_ha(self) -> float:
        return self.neta_m2 / 10_000.0


def _aviso_de_cobertura(cruzadas: int, catalogadas: int) -> str:
    """Lo que hay que decir siempre que se dé una superficie implantable."""
    if cruzadas == 0:
        return (
            "NO se ha cruzado con ninguna capa de protección: no hay ninguna descargada. "
            "Esta superficie es bruta, no implantable."
        )
    return (
        f"Cruzado con {cruzadas} de las {catalogadas} capas del catálogo. La superficie "
        f"restante puede estar afectada por restricciones que aún no se han descargado: "
        f"la cobertura es parcial y este resultado es provisional."
    )


def capas_disponibles_para_cruce(conn=None) -> list:
    """Qué capas de protección están descargadas y se van a aplicar de verdad.

    Quien configura el motor tiene derecho a saber qué restricciones entran en juego, no
    solo cuántas.
    """
    propia = conn is None
    conexion = conectar() if propia else None
    conn = conexion.__enter__() if propia else conn
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT capa, count(*)
                FROM capas.geometria
                GROUP BY capa
                ORDER BY count(*) DESC
                """
            )
            return [{"nombre": capa, "geometrias": n} for capa, n in cur.fetchall()]
    finally:
        if propia:
            conexion.__exit__(None, None, None)


def superficie_implantable(
    municipio: str, uso: str = "3_industrial", conn=None
) -> SuperficieImplantable:
    """La superficie de ese uso que queda tras restar lo protegido.

    El área se mide en geografía y no en grados: las geometrías están en 4326 y calcular
    sobre grados daría millonésimas sin sentido físico.
    """
    propia = conn is None
    conexion = conectar() if propia else None
    conn = conexion.__enter__() if propia else conn
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT count(*), coalesce(sum(ST_Area(geom::geography)), 0)
                FROM catastro.edificio
                WHERE municipio = %s AND uso = %s
                """,
                (municipio, uso),
            )
            edificios, bruta = cur.fetchone()

            # Lo que se solapa con alguna capa de protección. Se usa ST_Union para no
            # contar dos veces un edificio que caiga en dos figuras a la vez: sumar los
            # solapes por separado daría más superficie restringida que la que existe.
            cur.execute(
                """
                SELECT coalesce(sum(ST_Area(ST_Intersection(e.geom, p.protegido)::geography)), 0)
                FROM catastro.edificio e
                JOIN LATERAL (
                    SELECT ST_Union(g.geom) AS protegido
                    FROM capas.geometria g
                    WHERE ST_Intersects(g.geom, e.geom)
                ) p ON p.protegido IS NOT NULL
                WHERE e.municipio = %s AND e.uso = %s
                """,
                (municipio, uso),
            )
            restringida = cur.fetchone()[0] or 0

            cur.execute("SELECT count(DISTINCT capa) FROM capas.geometria")
            cruzadas = cur.fetchone()[0]

            cur.execute("SELECT count(*) FROM capas.capa")
            catalogadas = cur.fetchone()[0]
    finally:
        if propia:
            conexion.__exit__(None, None, None)

    return SuperficieImplantable(
        municipio=municipio,
        uso=uso,
        edificios=edificios,
        bruta_m2=float(bruta),
        restringida_m2=float(restringida),
        capas_cruzadas=cruzadas,
        capas_catalogadas=catalogadas,
        aviso=_aviso_de_cobertura(cruzadas, catalogadas),
    )
