"""Peajes de acceso a las redes de transporte y distribución.

Son un coste regulado, publicado en el BOE, y en algunas tecnologías pesan mucho. Un BESS
paga peaje por toda la energía que carga: olvidarlo no es un matiz, es inflar la
rentabilidad de forma sistemática.

Los valores salen de la Resolución de la CNMC de 18 de diciembre de 2025 (BOE-A-2025-26348),
vigente desde el 1 de enero de 2026. No están estimados: están copiados de su tabla.
"""

import pytest

from grid_core.finanzas.peajes import (
    FUENTE_PEAJES,
    GRUPOS,
    coste_energia_anual,
    grupo_por_tension,
    peaje_energia,
)


def test_la_fuente_esta_declarada_con_su_boe_y_su_vigencia():
    """Un peaje sin norma detrás no se puede defender ante nadie."""
    assert "BOE-A-2025-26348" in FUENTE_PEAJES
    assert "2026" in FUENTE_PEAJES


def test_estan_los_grupos_tarifarios_de_alta_tension():
    """Son los que aplican a plantas: 6.1 a partir de 30 kV."""
    for grupo in ("6.1 TD", "6.2 TD", "6.3 TD", "6.4 TD"):
        assert grupo in GRUPOS


def test_el_grupo_se_elige_por_la_tension_de_conexion():
    assert grupo_por_tension(20) == "3.0 TD"
    assert grupo_por_tension(45) == "6.1 TD"
    assert grupo_por_tension(132) == "6.2 TD"
    assert grupo_por_tension(220) == "6.3 TD"
    assert grupo_por_tension(400) == "6.4 TD"


def test_el_peaje_de_energia_baja_al_subir_de_tension():
    """Conectarse en alta sale más barato por MWh, y eso cambia el diseño de un proyecto."""
    assert peaje_energia("6.1 TD", periodo=1) > peaje_energia("6.3 TD", periodo=1)


def test_el_periodo_valle_es_mucho_mas_barato_que_la_punta():
    """Es exactamente por donde gana un BESS: carga en valle."""
    punta = peaje_energia("6.1 TD", periodo=1)
    valle = peaje_energia("6.1 TD", periodo=6)

    assert valle < punta / 50


def test_el_coste_anual_se_calcula_sobre_la_energia_cargada():
    """1 GWh cargado en periodo 1 a 6.1 TD."""
    coste = coste_energia_anual("6.1 TD", energia_mwh=1000, periodo=1)

    assert coste == pytest.approx(1000 * 1000 * peaje_energia("6.1 TD", 1))


def test_un_bess_que_carga_en_valle_paga_una_fraccion_de_lo_que_pagaria_en_punta():
    """El dato que decide si un BESS es negocio: cargar en el periodo equivocado se come
    el margen del arbitraje."""
    en_punta = coste_energia_anual("6.1 TD", 1000, periodo=1)
    en_valle = coste_energia_anual("6.1 TD", 1000, periodo=6)

    assert en_valle < en_punta / 50


def test_un_periodo_inexistente_no_devuelve_cero():
    """Cero sería un peaje gratis, y eso no existe."""
    with pytest.raises(ValueError):
        peaje_energia("6.1 TD", periodo=9)
