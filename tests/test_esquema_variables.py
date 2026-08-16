"""El catálogo de variables del motor, descrito para que lo pinte la plataforma.

La web no debería saber qué variables existen: se las pregunta al motor. Así, cuando
añadamos una nueva, el formulario aparece solo y nadie tiene que acordarse de tocar dos
sitios.

De cada variable hace falta más que su valor: qué significa, en qué unidad va, qué rango
es razonable, de dónde sale el valor base y si es un dato nuestro o algo que tiene que
aportar el usuario. Sin eso, un formulario de cuarenta campos es indescifrable.
"""

import pytest

from grid_core.motor.esquema import (
    VARIABLES,
    esquema_de,
    variables_sin_valor_base,
)


def test_toda_variable_se_explica_en_castellano_llano():
    for variable in VARIABLES:
        assert variable.etiqueta, f"{variable.nombre} no tiene etiqueta"
        assert variable.ayuda, f"{variable.nombre} no explica para qué sirve"


def test_toda_variable_dice_su_unidad():
    for variable in VARIABLES:
        assert variable.unidad is not None


def test_las_variables_se_agrupan_para_no_marear():
    grupos = {v.grupo for v in VARIABLES}

    assert "implantacion" in grupos
    assert "economicos" in grupos


def test_el_esquema_de_una_tecnologia_trae_sus_valores_base():
    esquema = esquema_de("BESS")

    ha_por_mw = next(v for v in esquema if v["nombre"] == "ha_por_mw")
    assert ha_por_mw["valor"] > 0
    assert ha_por_mw["unidad"] == "ha/MW"


def test_cada_tecnologia_trae_los_suyos():
    """Un BESS y una fotovoltaica no necesitan el mismo suelo por MW."""
    bess = {v["nombre"]: v["valor"] for v in esquema_de("BESS")}
    fv = {v["nombre"]: v["valor"] for v in esquema_de("FV")}

    assert fv["ha_por_mw"] > bess["ha_por_mw"]


def test_las_variables_sin_dato_se_senalan_para_que_las_aporte_el_usuario():
    """El CAPEX o el precio del suelo dependen del proyecto: el motor no los inventa."""
    faltan = variables_sin_valor_base("H2")

    assert faltan
    for nombre in faltan:
        variable = next(v for v in VARIABLES if v.nombre == nombre)
        assert variable.quien_lo_aporta == "usuario"


def test_cada_variable_con_valor_base_dice_de_donde_sale():
    """Es lo que permite enseñar la fuente en la plataforma."""
    for entrada in esquema_de("FV"):
        if entrada["valor"] is not None:
            assert entrada["procedencia"], f"{entrada['nombre']} no dice de dónde sale"


def test_el_esquema_avisa_de_los_rangos_razonables():
    """Para que la plataforma pueda avisar si alguien escribe un disparate."""
    esquema = esquema_de("FV")
    tir = next(v for v in esquema if v["nombre"] == "tir_minima")

    assert tir["minimo"] is not None and tir["maximo"] is not None


def test_una_tecnologia_desconocida_no_devuelve_un_esquema_vacio():
    with pytest.raises(KeyError):
        esquema_de("FUSION")
