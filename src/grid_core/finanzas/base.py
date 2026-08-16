"""Los valores de coste con los que arranca el motor.

Si alguien abre la plataforma y no hay ningún número, no puede hacer nada: el motor tiene
que arrancar con algo. Pero ese algo solo puede ser lo que tenemos medido de verdad.

Hoy hay coste propio de BESS y de fotovoltaica, sacados de proyectos reales. De eólica,
centro de datos e hidrógeno no hay, y el motor lo dice en vez de disimularlo con una cifra
razonable. Una TIR calculada sobre un CAPEX inventado es peor que no tener TIR: parece un
resultado.
"""

from dataclasses import dataclass

# Cuánto vale un año de OPEX expresado como fracción del CAPEX, cuando solo tenemos el
# OPEX en otra unidad. Se usa únicamente para poder comparar, nunca para presentar.
TECNOLOGIAS_CONOCIDAS = ("FV", "EOL", "BESS", "DC", "H2")


@dataclass
class CoberturaCostes:
    con_datos: tuple[str, ...]
    sin_datos: tuple[str, ...]

    def resumen(self) -> str:
        if not self.con_datos:
            return (
                "No hay coste base para ninguna tecnología: todos los valores los aporta "
                "el usuario."
            )
        texto = f"Coste base disponible para {', '.join(self.con_datos)}."
        if self.sin_datos:
            texto += (
                f" Para {', '.join(self.sin_datos)} no hay dato propio: lo aporta el "
                f"usuario."
            )
        return texto


def costes_base(conn, tecnologia: str) -> dict:
    """CAPEX y OPEX de arranque para una tecnología, con su procedencia.

    El CAPEX sale de sumar las partidas en EUR/MW de la fuente más reciente que tengamos
    para esa tecnología. Si no hay ninguna, se devuelve None: el motor preguntará.
    """
    with conn.cursor() as cur:
        # Se suma dentro de UNA sola fuente, nunca entre fuentes. Mezclarlas da números
        # sin sentido: sumar el BESS greenfield (838.000 EUR/MW) con el de hibridación
        # (336.170) daba 1.174.170, que no es el coste de nada.
        cur.execute(
            """
            SELECT fuente, sum(importe)::float, max(fecha), count(*)
            FROM costes.precio
            WHERE tecnologia = %s
              AND unidad IN ('EUR/MW', 'EUR/MWp')
              AND concepto NOT ILIKE '%%total%%'
            GROUP BY fuente
            ORDER BY max(fecha) DESC, count(*) DESC
            LIMIT 1
            """,
            (tecnologia,),
        )
        fila = cur.fetchone()
        fuente_capex, capex, fecha = (fila[0], fila[1], fila[2]) if fila else (None, None, None)

        cur.execute(
            """
            SELECT importe::float, fuente FROM costes.precio
            WHERE tecnologia = %s AND unidad IN ('EUR/MW/anio', 'EUR/MWp/anio')
            ORDER BY fecha DESC LIMIT 1
            """,
            (tecnologia,),
        )
        fila_opex = cur.fetchone()

    return {
        "capex_eur_mw": capex,
        "_fuente_capex": fuente_capex or "",
        "_fecha_capex": str(fecha) if fecha else "",
        "opex_eur_mw_anio": fila_opex[0] if fila_opex else None,
        "_fuente_opex": fila_opex[1] if fila_opex else "",
    }


def cobertura_de(conn) -> CoberturaCostes:
    """De qué tecnologías tenemos coste propio y de cuáles no."""
    con, sin = [], []
    for tecnologia in TECNOLOGIAS_CONOCIDAS:
        if costes_base(conn, tecnologia)["capex_eur_mw"] is not None:
            con.append(tecnologia)
        else:
            sin.append(tecnologia)
    return CoberturaCostes(con_datos=tuple(con), sin_datos=tuple(sin))
