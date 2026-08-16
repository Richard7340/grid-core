"""El criterio con el que se acepta o descarta una oportunidad.

Imita cómo decide alguien con experiencia: primero mira lo que la mata (no hay capacidad,
no hay suelo, hay un bloqueante encima), y solo a lo que sobrevive le hace el trabajo caro
de valorar. Y cuando falta un dato NO decide: lo dice.

Esa última parte es la que evita el desastre. Un criterio que ante la duda descarta pierde
oportunidades buenas en silencio; uno que ante la duda acepta cuela proyectos inviables.
Ninguno de los dos vale: hay que declarar la duda.
"""

import pytest

from grid_core.analisis.criterio import Umbrales, Veredicto, evaluar


def _caso(**cambios):
    base = dict(
        tecnologia="BESS", potencia_mw=5.0, capacidad_nudo_mw=20.0,
        superficie_libre_ha=10.0, distancia_nudo_m=800, tir=0.12,
        bloqueantes_comprobados=True, bloqueantes_encontrados=(),
    )
    base.update(cambios)
    return base


def test_una_oportunidad_completa_y_rentable_se_acepta():
    resultado = evaluar(**_caso())

    assert resultado.decision == "viable"
    assert resultado.es_concluyente is True


def test_sin_capacidad_suficiente_en_el_nudo_se_descarta():
    """Lo primero que mira cualquiera: si el nudo no da, no hay proyecto."""
    resultado = evaluar(**_caso(potencia_mw=50.0, capacidad_nudo_mw=20.0))

    assert resultado.decision == "descartada"
    assert "capacidad" in resultado.motivos[0].lower()


def test_sin_suelo_suficiente_se_descarta():
    """5 MW de BESS necesitan 1,25 ha; con 0,5 no caben."""
    resultado = evaluar(**_caso(superficie_libre_ha=0.5))

    assert resultado.decision == "descartada"
    assert any("suelo" in m.lower() or "superficie" in m.lower() for m in resultado.motivos)


def test_un_bloqueante_encima_descarta():
    resultado = evaluar(**_caso(bloqueantes_encontrados=("red_natura_2000",)))

    assert resultado.decision == "descartada"
    assert "red_natura_2000" in resultado.motivos[0]


def test_si_no_se_pudieron_comprobar_los_bloqueantes_no_se_decide():
    """El caso peligroso: sin Red Natura consultada, un 'viable' es una promesa vacía."""
    resultado = evaluar(**_caso(bloqueantes_comprobados=False))

    assert resultado.decision == "sin_determinar"
    assert resultado.es_concluyente is False


def test_una_tir_por_debajo_del_umbral_no_se_descarta_sino_que_se_marca():
    """No es lo mismo imposible que poco rentable: lo segundo cambia con el precio de
    mercado o con una oferta mejor, y merece quedar a la vista."""
    resultado = evaluar(**_caso(tir=0.04))

    assert resultado.decision == "marginal"
    assert resultado.es_concluyente is True


def test_sin_tir_no_se_inventa_una_decision_economica():
    """Falta el modelo financiero: se puede decir que es viable técnicamente y nada más."""
    resultado = evaluar(**_caso(tir=None))

    assert resultado.decision == "viable_tecnicamente"
    assert any("financier" in m.lower() or "tir" in m.lower() for m in resultado.motivos)


def test_los_umbrales_son_parametros_y_no_estan_escondidos_en_el_codigo():
    exigente = Umbrales(tir_minima=0.20)

    resultado = evaluar(**_caso(tir=0.12), umbrales=exigente)

    assert resultado.decision == "marginal"


def test_el_veredicto_dice_siempre_por_que():
    """Una decisión sin motivo no se puede discutir con un cliente."""
    for caso in (_caso(), _caso(tir=0.02), _caso(bloqueantes_comprobados=False)):
        assert evaluar(**caso).motivos
