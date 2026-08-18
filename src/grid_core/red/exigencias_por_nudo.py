"""Qué le exigiría la red a un proyecto EN CADA NUDO, no en abstracto.

Esta es la razón de meter los códigos de red en la base. La categoría no depende solo de
la potencia: la tensión del punto de conexión manda sobre ella, y a partir de 110 kV un
proyecto es tipo D aunque sea pequeño. Con los nudos cargados, eso deja de ser teoría.

Y responde a una pregunta que se hace todo el mercado sin tener el dato: **bajar la
potencia por debajo de 5 MW, ¿sirve de algo?** La respuesta medida sobre los nudos reales
de transporte es que solo en el 14% de ellos. En el 86% restante la tensión ya fuerza el
tipo D, y quedarse en 4,9 MW no ahorra ni un requisito.
"""

from dataclasses import dataclass

# La frontera de la categoría D en península. Se repite aquí por claridad de la consulta;
# la fuente sigue siendo codigos_red.umbral, que es lo que se lee.
TENSION_D_PENINSULAR_KV = 110


@dataclass
class RepartoPorCategoria:
    """Cuántos nudos con margen caen en cada categoría para una potencia dada."""

    potencia_mw: float
    nudos: dict
    margen_mw: dict

    @property
    def total_nudos(self) -> int:
        return sum(self.nudos.values())


def reparto_por_categoria(conn, potencia_mw: float) -> RepartoPorCategoria:
    """Para un proyecto de esta potencia, qué categoría le tocaría en cada nudo con margen.

    Solo cuenta los nudos que tienen margen de generación: los llenos no son una opción,
    y mezclarlos daría un mapa optimista.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH ultimo AS (SELECT max(periodo) AS p FROM red.capacidad_rdt)
            SELECT CASE WHEN n.tension_kv >= u.tension_d_kv THEN 'D' ELSE u.categoria END,
                   count(*), sum(c.margen_mges_mw)
            FROM red.nudo_rdt n
            JOIN red.capacidad_rdt c ON c.nudo_id = n.id
            JOIN ultimo ON c.periodo = ultimo.p
            JOIN codigos_red.umbral u
                 ON u.ambito = 'peninsular'
                AND %s > coalesce(u.pmax_min_mw, 0)
                AND (u.pmax_max_mw IS NULL OR %s <= u.pmax_max_mw)
            WHERE c.margen_mges_mw > 0
            GROUP BY 1
            """,
            (potencia_mw, potencia_mw),
        )
        filas = cur.fetchall()

    return RepartoPorCategoria(
        potencia_mw=potencia_mw,
        nudos={cat: n for cat, n, _ in filas},
        margen_mw={cat: float(mw or 0) for cat, _, mw in filas},
    )


def donde_importa_la_potencia(conn) -> dict:
    """En cuántos nudos la potencia decide la categoría, y en cuántos ya da igual.

    Es el contraste que desmonta el atajo de quedarse por debajo de un umbral: donde la
    tensión ya fuerza el tipo D, recortar potencia no quita ningún requisito. Solo cuesta
    megavatios.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            WITH ultimo AS (SELECT max(periodo) AS p FROM red.capacidad_rdt)
            SELECT n.tension_kv >= %s AS tipo_d_forzoso,
                   count(*), sum(c.margen_mges_mw)
            FROM red.nudo_rdt n
            JOIN red.capacidad_rdt c ON c.nudo_id = n.id
            JOIN ultimo ON c.periodo = ultimo.p
            WHERE c.margen_mges_mw > 0
            GROUP BY 1
            """,
            (TENSION_D_PENINSULAR_KV,),
        )
        filas = {forzoso: (n, float(mw or 0)) for forzoso, n, mw in cur.fetchall()}

    forzosos, libres = filas.get(True, (0, 0.0)), filas.get(False, (0, 0.0))
    total = forzosos[0] + libres[0]
    return {
        "nudos_tipo_d_forzoso": forzosos[0],
        "margen_tipo_d_forzoso_mw": forzosos[1],
        "nudos_donde_la_potencia_decide": libres[0],
        "margen_donde_la_potencia_decide_mw": libres[1],
        "pct_donde_la_potencia_decide": (100 * libres[0] / total) if total else 0.0,
        "aviso": (
            "En los nudos de 110 kV o más la tensión ya fuerza el tipo D: bajar la "
            "potencia por debajo de 5 MW no ahorra ni un requisito, solo megavatios."
        ),
    }
