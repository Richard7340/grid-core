"""Cuánto suelo queda libre de verdad alrededor de un punto de conexión.

Es el número que faltaba: hasta ahora sabíamos si una capa tocaba o no, pero no cuánta
superficie dejaba. Y sin eso no se puede decir si cabe un proyecto.

La regla del módulo: **solo cuenta como libre lo que se ha podido comprobar**. Si una capa
bloqueante no está descargada, no se resta nada suyo, pero el resultado sale marcado como
incompleto. Devolver un porcentaje sin decirlo sería prometer suelo que quizá no existe.
"""

import pytest

from grid_core.analisis.suelo import SueloDisponible, evaluar_suelo


def test_sin_afecciones_todo_el_anillo_esta_libre():
    resultado = evaluar_suelo(
        superficie_anillo_ha=100.0, afectada_ha=0.0, capas_comprobadas=("red_natura_2000",),
        capas_exigidas=("red_natura_2000",),
    )

    assert resultado.libre_ha == pytest.approx(100.0)
    assert resultado.porcentaje == pytest.approx(100.0)
    assert resultado.es_fiable is True


def test_la_superficie_afectada_se_descuenta():
    resultado = evaluar_suelo(100.0, 30.0, ("red_natura_2000",), ("red_natura_2000",))

    assert resultado.libre_ha == pytest.approx(70.0)
    assert resultado.porcentaje == pytest.approx(70.0)


def test_si_falta_comprobar_una_capa_el_resultado_no_es_fiable():
    """El caso peligroso: decir que hay 70 ha libres sin haber mirado los montes."""
    resultado = evaluar_suelo(
        100.0, 30.0,
        capas_comprobadas=("red_natura_2000",),
        capas_exigidas=("red_natura_2000", "montes_utilidad_publica"),
    )

    assert resultado.es_fiable is False
    assert "montes_utilidad_publica" in resultado.sin_comprobar


def test_lo_no_fiable_sigue_dando_el_numero_pero_como_maximo():
    """Sirve para trabajar: es una cota superior, nunca puede haber más suelo que ese."""
    resultado = evaluar_suelo(100.0, 30.0, ("red_natura_2000",), ("red_natura_2000", "montes"))

    assert resultado.libre_ha == pytest.approx(70.0)
    assert resultado.es_cota_superior is True


def test_cabe_un_proyecto_si_hay_suelo_de_sobra():
    resultado = evaluar_suelo(100.0, 30.0, ("a",), ("a",))

    assert resultado.cabe(necesarias_ha=50.0) is True


def test_no_cabe_si_falta_suelo():
    resultado = evaluar_suelo(100.0, 80.0, ("a",), ("a",))

    assert resultado.cabe(necesarias_ha=50.0) is False


def test_con_datos_incompletos_no_se_afirma_que_cabe():
    """Puede caber, pero afirmarlo sería prometer suelo sin haberlo comprobado."""
    resultado = evaluar_suelo(100.0, 10.0, ("a",), ("a", "b"))

    assert resultado.cabe(necesarias_ha=50.0) is None


def test_una_afeccion_mayor_que_el_anillo_no_da_superficie_negativa():
    resultado = evaluar_suelo(100.0, 150.0, ("a",), ("a",))

    assert resultado.libre_ha == 0.0
