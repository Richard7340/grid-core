"""El expediente de oportunidad: todo lo que el sistema sabe, y qué falta para decidir.

Es la pieza que corona el resto. Junta la red, la normativa, los códigos técnicos, la
superficie implantable y la potencia que cabe, y responde la pregunta con la que empieza
cualquier operación: «¿qué hay aquí y qué me falta para saber si interesa?».

La segunda mitad de esa pregunta importa tanto como la primera. El sistema NO trae CAPEX ni
OPEX por defecto, y las horas equivalentes dependen de la zona: sin esos tres datos no hay
TIR posible. Un expediente que devolviera una rentabilidad inventándolos sería peor que uno
que no la devuelve, porque nadie sabría que el número no vale.
"""

import pytest

from grid_core.analisis.expediente import expediente_de

pytestmark = pytest.mark.db

# Un punto en Alicante, provincia ya cargada entera. Real para que falle si algo cambia.
ALICANTE = (38.35, -0.53)


# ---------------------------------------------------------------------------
# Lo que el sistema sí sabe
# ---------------------------------------------------------------------------

def test_reune_los_nudos_del_entorno(auditoria):
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    assert e.contexto.nudos


def test_trae_la_superficie_implantable_de_la_zona():
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    assert e.superficie_implantable_ha >= 0


def test_convierte_la_superficie_en_potencia():
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30, ocupacion=0.5)

    assert e.potencia_instalable_mw >= 0


def test_una_ocupacion_mayor_da_mas_potencia():
    poca = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30, ocupacion=0.3)
    mucha = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30, ocupacion=0.9)

    assert mucha.potencia_instalable_mw >= poca.potencia_instalable_mw


def test_incluye_el_dictamen_juridico(auditoria):
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    assert e.contexto.dictamen is not None


# ---------------------------------------------------------------------------
# Lo que falta, que es la otra mitad del expediente
# ---------------------------------------------------------------------------

def test_dice_que_datos_faltan_para_calcular_la_rentabilidad():
    """Sin CAPEX, OPEX y horas equivalentes no hay TIR, y hay que decirlo."""
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    assert e.faltan_para_tir


def test_no_devuelve_una_tir_inventada():
    """Un número falso es peor que ninguno: nadie sabría que no vale."""
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    assert e.tir is None


def test_cada_dato_que_falta_dice_quien_debe_aportarlo():
    """«Falta el CAPEX» no basta: hay que saber si lo pone el sistema o el usuario."""
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    for hueco in e.faltan_para_tir:
        assert hueco["quien"] in ("usuario", "sistema")


def test_las_horas_equivalentes_las_debe_aportar_el_usuario():
    """Dependen de la zona y de la tecnología: inventarlas falsearía toda la energía."""
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    horas = [h for h in e.faltan_para_tir if "horas" in h["dato"]]
    assert horas and horas[0]["quien"] == "usuario"


# ---------------------------------------------------------------------------
# El expediente completo se lee de una vez
# ---------------------------------------------------------------------------

def test_se_puede_saber_de_un_vistazo_si_hay_algo_que_mirar():
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    assert isinstance(e.merece_la_pena_mirar, bool)


def test_un_punto_sin_nada_alrededor_lo_dice_sin_reventar():
    e = expediente_de(38.0, -20.0, tecnologia="FV", radio_km=20)

    assert not e.contexto.nudos
    assert e.merece_la_pena_mirar is False


def test_el_expediente_avisa_de_la_cobertura_parcial_de_capas():
    """Se hereda del cálculo de implantable: sigue habiendo una capa de 10.097."""
    e = expediente_de(*ALICANTE, tecnologia="FV", radio_km=30)

    assert "capas" in e.avisos.lower() or "parcial" in e.avisos.lower()
