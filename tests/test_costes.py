"""Los datos de coste que alimentan el modelo financiero.

Regla de este esquema: **ningún precio entra sin fuente, fecha y nivel de fiabilidad**.
Un precio sin fecha es inservible a los seis meses, uno sin proveedor no se puede volver
a pedir, y confundir una estimación con una oferta firme es lo que hace que un modelo
prometa lo que no puede cumplir.
"""

import pytest

from grid_core.finanzas.costes import FIABILIDADES, cuadra_con_el_total, resumen_capex


def test_las_fiabilidades_van_de_lo_firme_a_lo_estimado():
    """Enseñar una estimación como si fuera una oferta es prometer lo que no se tiene."""
    assert FIABILIDADES == ("oferta_firme", "oferta_indicativa", "historico_propio", "estimacion")


def test_una_extraccion_que_no_cuadra_con_su_total_se_rechaza():
    """Caso real: al leer el modelo BESS se arrastraron los honorarios del desarrollador
    y el CAPEX salió 1.438.965 EUR/MW en vez de 838.000. El total declarado en el propio
    Excel es lo que lo destapó."""
    assert cuadra_con_el_total(838_000, declarado=838_000) is True
    assert cuadra_con_el_total(1_438_965, declarado=838_000) is False


def test_se_admite_una_diferencia_de_redondeo():
    assert cuadra_con_el_total(837_999, declarado=838_000) is True


def test_el_resumen_agrupa_por_familia():
    partidas = [
        {"notas": "familia: equipos", "importe": 418_000, "unidad": "EUR/MW"},
        {"notas": "familia: obra_civil_montaje", "importe": 48_000, "unidad": "EUR/MW"},
        {"notas": "familia: obra_civil_montaje", "importe": 20_000, "unidad": "EUR/MW"},
    ]

    resumen = resumen_capex(partidas)

    assert resumen["equipos"] == 418_000
    assert resumen["obra_civil_montaje"] == 68_000


def test_el_resumen_ignora_lo_que_no_esta_en_euros_por_mw():
    """El OPEX va en otras unidades y no se puede sumar con el CAPEX."""
    partidas = [
        {"notas": "familia: equipos", "importe": 418_000, "unidad": "EUR/MW"},
        {"notas": "OPEX · om_fijo", "importe": 4, "unidad": "EUR/kW/anio"},
    ]

    assert sum(resumen_capex(partidas).values()) == 418_000
