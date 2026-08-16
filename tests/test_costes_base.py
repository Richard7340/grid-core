"""Los valores de coste con los que arranca el motor.

Si el usuario abre la plataforma y no hay ningún número, no puede hacer nada. Así que el
motor arranca con lo que tenemos medido — y solo con eso. Donde no tenemos dato, se dice;
no se rellena con una cifra plausible que acabaría en una TIR enseñada a un inversor.

Hoy tenemos coste propio de BESS y de fotovoltaica, de proyectos reales. De eólica, centro
de datos e hidrógeno no tenemos, y el motor lo declara en lugar de disimularlo.
"""

import pytest

from grid_core.finanzas.base import CoberturaCostes, cobertura_de, costes_base
from grid_core.migraciones import aplicar_esquema


@pytest.fixture
def conn_costes(conn):
    """Base con las partidas mínimas del BESS, para que el test no dependa de lo que
    alguien haya cargado a mano."""
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE costes.precio CASCADE")
        for concepto, importe in (
            ("BESS container + PCS + EMS", 418_000),
            ("Transformer station + MV switchgear", 202_000),
            ("Civil works", 84_000),
            ("Engineering + permits", 86_000),
            ("Contingency", 48_000),
        ):
            cur.execute(
                """INSERT INTO costes.precio (tecnologia, concepto, unidad, importe,
                   fuente, fecha, fiabilidad)
                   VALUES ('BESS', %s, 'EUR/MW', %s,
                   'Modelo BESS 5MW Goose FINAL', '2026-08-09', 'historico_propio')""",
                (concepto, importe),
            )
    conn.commit()
    yield conn
    with conn.cursor() as cur:
        cur.execute("TRUNCATE costes.precio CASCADE")
    conn.commit()


@pytest.mark.db
def test_el_bess_arranca_con_el_capex_de_nuestro_modelo(conn_costes):
    valores = costes_base(conn_costes, "BESS")

    assert valores["capex_eur_mw"] == pytest.approx(838_000, rel=0.01)


@pytest.mark.db
def test_el_capex_trae_de_donde_sale(conn_costes):
    valores = costes_base(conn_costes, "BESS")

    assert "Goose" in valores["_fuente_capex"] or "modelo" in valores["_fuente_capex"].lower()


@pytest.mark.db
def test_donde_no_hay_dato_no_se_inventa(conn_costes):
    """De eólica no tenemos coste propio: sale a None, no a un número razonable."""
    valores = costes_base(conn_costes, "EOL")

    assert valores.get("capex_eur_mw") is None


@pytest.mark.db
def test_el_sistema_sabe_decir_de_que_tecnologias_tiene_costes(conn_costes):
    cobertura = cobertura_de(conn_costes)

    assert "BESS" in cobertura.con_datos
    assert "EOL" in cobertura.sin_datos


def test_la_cobertura_se_explica_en_una_frase():
    cobertura = CoberturaCostes(con_datos=("BESS", "FV"), sin_datos=("EOL", "DC", "H2"))

    frase = cobertura.resumen()

    assert "BESS" in frase and "EOL" in frase
    assert "aport" in frase.lower()


def test_sin_datos_para_ninguna_tecnologia_lo_dice_claro():
    cobertura = CoberturaCostes(con_datos=(), sin_datos=("FV",))

    assert "ningún" in cobertura.resumen().lower() or "no hay" in cobertura.resumen().lower()


@pytest.mark.db
def test_no_se_suman_partidas_de_fuentes_distintas(conn_costes):
    """Caso real: sumar el BESS greenfield (838.000 EUR/MW) con el de hibridación
    (336.170) daba 1.174.170 EUR/MW, que no es el coste de ningún proyecto."""
    with conn_costes.cursor() as cur:
        cur.execute(
            """INSERT INTO costes.precio (tecnologia, concepto, unidad, importe,
               fuente, fecha, fiabilidad)
               VALUES ('BESS', 'CAPEX en hibridación', 'EUR/MW', 336170,
               'Deal hibridación SVJ', '2026-08-09', 'historico_propio')"""
        )
    conn_costes.commit()

    valores = costes_base(conn_costes, "BESS")

    assert valores["capex_eur_mw"] < 900_000
