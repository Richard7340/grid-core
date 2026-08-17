"""Recortar las geometrías de suelo contra el anillo antes de medirlas.

El error que motiva este módulo: el WFS del SIU devuelve los polígonos municipales
COMPLETOS que tocan el recuadro de consulta, no la parte que cae dentro. Sumar sus áreas
tal cual daba 84.642 ha para un anillo de 5 km que solo tiene 7.853 — diez veces más
suelo del que existe.

La superficie de un anillo es conocida y fija, así que sirve de comprobación: la suma de
las clases recortadas NUNCA puede pasarse de ella.
"""

import pytest

from grid_core.analisis.recorte import (
    cuadra_con_el_anillo,
    reparte_por_clase,
)


def test_lo_recortado_no_puede_superar_el_anillo():
    """La comprobación que habría cazado el error de ayer al instante."""
    assert cuadra_con_el_anillo(por_clase={"no_urbanizable": 7000.0}, anillo_ha=7853.0)
    assert not cuadra_con_el_anillo(por_clase={"no_urbanizable": 84_642.0}, anillo_ha=7853.0)


def test_se_admite_un_pequeno_exceso_por_redondeo():
    """Las intersecciones de PostGIS traen error numérico, pero no del 1000%."""
    assert cuadra_con_el_anillo({"a": 7854.0}, anillo_ha=7853.0)


def test_lo_que_no_esta_clasificado_se_cuenta_aparte():
    """Si las clases suman menos que el anillo, el resto es suelo sin clasificar. No es
    admisible ni inadmisible: es desconocido, y debe verse."""
    reparto = reparte_por_clase({"no_urbanizable": 5000.0, "urbano": 1000.0}, anillo_ha=7853.0)

    assert reparto["sin_clasificar"] == pytest.approx(1853.0)


def test_si_las_clases_cubren_el_anillo_no_queda_nada_sin_clasificar():
    reparto = reparte_por_clase({"no_urbanizable": 7853.0}, anillo_ha=7853.0)

    assert reparto["sin_clasificar"] == pytest.approx(0.0)


def test_el_reparto_conserva_las_clases_originales():
    reparto = reparte_por_clase({"no_urbanizable": 5000.0}, anillo_ha=7853.0)

    assert reparto["no_urbanizable"] == pytest.approx(5000.0)


def test_un_reparto_imposible_se_rechaza_en_vez_de_recortarse_en_silencio():
    """Recortarlo calladamente escondería el error en lugar de enseñarlo."""
    with pytest.raises(ValueError, match="anillo"):
        reparte_por_clase({"no_urbanizable": 84_642.0}, anillo_ha=7853.0)
