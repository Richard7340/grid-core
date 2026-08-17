"""Qué se evalúa: solo lo técnico, o también lo económico.

No todo el mundo quiere lo mismo. Un ingeniero buscando dónde cabe un proyecto no necesita
una TIR; un fondo mirando dónde poner dinero no se conforma con que quepa.

Y hay una razón de fondo para que el modo técnico exista: si obligásemos a meter CAPEX y
precio de suelo para poder filtrar, quien no los tenga se los inventaría. Mejor que pueda
trabajar con lo que sabe y que el resultado diga hasta dónde llega.
"""

import pytest

from grid_core.analisis.criterio import Umbrales, evaluar
from grid_core.motor.parametros import Parametros


def _caso(**cambios):
    base = dict(
        tecnologia="BESS", potencia_mw=5.0, capacidad_nudo_mw=20.0,
        superficie_libre_ha=10.0, distancia_nudo_m=800, tir=None,
        bloqueantes_comprobados=True, bloqueantes_encontrados=(),
    )
    base.update(cambios)
    return base


def test_por_defecto_se_evalua_todo():
    assert Parametros.base("BESS").modo == "tecnico_economico"


def test_en_modo_tecnico_no_hace_falta_la_tir():
    """Sin TIR, el veredicto es viable y no 'viable técnicamente pendiente de finanzas'."""
    umbrales = Umbrales(modo="tecnico")

    resultado = evaluar(**_caso(), umbrales=umbrales)

    assert resultado.decision == "viable"


def test_en_modo_tecnico_una_tir_mala_no_descarta():
    """Se pidió no evaluar lo económico: colar el criterio financiero por la puerta de
    atrás sería no respetar lo que el usuario eligió."""
    umbrales = Umbrales(modo="tecnico")

    resultado = evaluar(**_caso(tir=0.01), umbrales=umbrales)

    assert resultado.decision == "viable"


def test_en_modo_completo_sin_tir_se_dice_que_falta():
    resultado = evaluar(**_caso(), umbrales=Umbrales(modo="tecnico_economico"))

    assert resultado.decision == "viable_tecnicamente"


def test_en_modo_completo_una_tir_baja_marca_marginal():
    resultado = evaluar(**_caso(tir=0.02), umbrales=Umbrales(modo="tecnico_economico"))

    assert resultado.decision == "marginal"


def test_el_modo_tecnico_sigue_descartando_por_lo_tecnico():
    """No es un modo permisivo: es un modo que no mira dinero."""
    umbrales = Umbrales(modo="tecnico")

    resultado = evaluar(**_caso(capacidad_nudo_mw=1.0), umbrales=umbrales)

    assert resultado.decision == "descartada"


def test_el_modo_se_elige_desde_los_parametros():
    p = Parametros.base("FV").con(modo="tecnico")

    assert p.modo == "tecnico"
    assert "modo" in p.modificados


def test_un_modo_inventado_se_rechaza():
    with pytest.raises(ValueError, match="modo"):
        Umbrales(modo="lo_que_sea")
