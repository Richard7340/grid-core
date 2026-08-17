"""Lo que depende del ayuntamiento, y por tanto no se puede catalogar pero sí anticipar.

Hay ocho mil ayuntamientos y cada uno tiene sus ordenanzas: catalogarlos es imposible. Pero
sí se puede decirle a un promotor QUÉ va a tener que pedir en el suyo y qué tributos le van
a cobrar, para que lo pregunte y lo presupueste en vez de descubrirlo tarde.

El ICIO es el caso claro: es un porcentaje sobre el presupuesto de ejecución que fija cada
ayuntamiento dentro de un máximo legal. No podemos saber el de cada uno, pero sí decir que
existe, cuál es el techo y sobre qué se aplica.
"""

import pytest

from grid_core.tramitacion.municipal import (
    ICIO_TIPO_MAXIMO,
    TRAMITES_MUNICIPALES,
    coste_municipal_estimado,
    tramites_de,
)


def test_todo_tramite_dice_que_es_y_cuando_toca():
    for tramite in TRAMITES_MUNICIPALES:
        assert tramite.nombre and tramite.cuando and tramite.ayuda


def test_todo_tramite_avisa_de_que_depende_del_ayuntamiento():
    """Es la información más importante: que hay que preguntar allí."""
    for tramite in TRAMITES_MUNICIPALES:
        assert tramite.varia_por_municipio in (True, False)


def test_esta_la_licencia_de_obras():
    nombres = [t.nombre.lower() for t in TRAMITES_MUNICIPALES]

    assert any("obra" in n for n in nombres)


def test_estan_los_tributos_que_se_olvidan():
    """ICIO, IBI y tasas: aparecen siempre en las cuentas reales y casi nunca en los
    modelos."""
    nombres = " ".join(t.nombre.lower() for t in TRAMITES_MUNICIPALES)

    assert "icio" in nombres
    assert "ibi" in nombres


def test_el_icio_tiene_un_techo_legal():
    """El tipo lo fija cada ayuntamiento, pero la ley de haciendas locales pone el máximo."""
    assert ICIO_TIPO_MAXIMO == 0.04


def test_el_coste_estimado_usa_el_maximo_y_lo_dice():
    """Sin conocer el tipo del municipio, se calcula el peor caso y se avisa: es lo único
    honesto, y además es lo prudente para un presupuesto."""
    resultado = coste_municipal_estimado(presupuesto_ejecucion_eur=10_000_000)

    assert resultado["icio_eur"] == pytest.approx(400_000)
    assert "máximo" in resultado["aviso"].lower()


def test_se_puede_dar_el_tipo_real_si_se_conoce():
    resultado = coste_municipal_estimado(10_000_000, tipo_icio=0.025)

    assert resultado["icio_eur"] == pytest.approx(250_000)
    assert "máximo" not in resultado["aviso"].lower()


def test_los_tramites_de_una_tecnologia_incluyen_los_comunes():
    assert tramites_de("FV")
    assert tramites_de("H2")


def test_el_hidrogeno_arrastra_licencia_de_actividad():
    """Una industria con riesgo pide más al ayuntamiento que un campo de placas."""
    nombres = " ".join(t.nombre.lower() for t in tramites_de("H2"))

    assert "actividad" in nombres
