"""Todas las variables del motor, en un sitio y editables.

Es lo que permite que cada usuario filtre con SUS criterios: su CAPEX, su TIR mínima, sus
distancias, su precio de suelo. El motor no cambia; cambian los parámetros.

Y lo que este módulo tiene que hacer bien, más que guardar números, es **recordar cuáles
ha tocado el usuario**. Si alguien mete su propio CAPEX y le sale una TIR estupenda, el
informe tiene que decir que sale con sus números y no con los nuestros. Sin esa
trazabilidad, el sistema se convierte en una máquina de justificar lo que uno ya quería.
"""

import pytest

from grid_core.motor.parametros import Parametros


def test_nace_con_los_valores_base_del_sistema():
    p = Parametros.base("BESS")

    assert p.tecnologia == "BESS"
    assert p.ha_por_mw > 0
    assert p.tir_minima > 0


def test_los_valores_base_vienen_de_donde_los_medimos():
    """El ha/MW sale del catálogo de tecnologías, no de un número suelto aquí."""
    from grid_core.analisis.tecnologias import TECNOLOGIAS

    p = Parametros.base("FV")

    assert p.ha_por_mw == TECNOLOGIAS["FV"].ha_por_mw


def test_el_usuario_puede_cambiar_lo_que_quiera():
    p = Parametros.base("BESS").con(tir_minima=0.15, capex_eur_mw=700_000)

    assert p.tir_minima == 0.15
    assert p.capex_eur_mw == 700_000


def test_cambiar_no_toca_el_original():
    """Cada usuario trabaja con su copia sin pisar a los demás."""
    original = Parametros.base("BESS")
    modificado = original.con(tir_minima=0.15)

    assert original.tir_minima != 0.15
    assert modificado.tir_minima == 0.15


def test_el_sistema_recuerda_que_cambio_el_usuario():
    """Sin esto, una TIR calculada con supuestos propios parecería nuestra."""
    p = Parametros.base("BESS").con(capex_eur_mw=500_000, tir_minima=0.20)

    assert set(p.modificados) == {"capex_eur_mw", "tir_minima"}


def test_lo_no_tocado_no_figura_como_modificado():
    p = Parametros.base("BESS").con(tir_minima=0.20)

    assert "ha_por_mw" not in p.modificados


def test_los_cambios_se_acumulan_al_encadenar():
    p = Parametros.base("FV").con(tir_minima=0.10).con(precio_suelo_eur_ha=12_000)

    assert set(p.modificados) == {"tir_minima", "precio_suelo_eur_ha"}


def test_hay_una_frase_lista_para_el_informe():
    """La que separa nuestros supuestos de los suyos."""
    p = Parametros.base("BESS").con(capex_eur_mw=500_000)

    assert "capex_eur_mw" in p.aviso_de_supuestos()
    assert "usuario" in p.aviso_de_supuestos().lower()


def test_sin_cambios_el_aviso_dice_que_son_los_valores_del_sistema():
    p = Parametros.base("BESS")

    assert "sistema" in p.aviso_de_supuestos().lower()


def test_no_se_puede_inventar_un_parametro_que_no_existe():
    """Un nombre mal escrito se tragaría el cambio en silencio y el usuario creería que
    lo aplicó."""
    with pytest.raises(ValueError, match="desconocid"):
        Parametros.base("BESS").con(tir_minma=0.15)


def test_una_tecnologia_desconocida_no_arranca():
    with pytest.raises(KeyError):
        Parametros.base("FUSION")
