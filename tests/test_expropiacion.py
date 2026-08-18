"""Qué pasa cuando el promotor NO consigue acuerdo con el propietario del suelo.

El hallazgo que gobierna este módulo es que **un almacenamiento stand-alone no puede
expropiar**. Y no es un olvido del legislador: la utilidad pública la tuvo 29 días, entre
junio y julio de 2025, y la perdió cuando el Congreso derogó el decreto que se la daba.
Cuando el Gobierno volvió al asunto en marzo de 2026, se la dio solo al bombeo hidráulico.

Para un modelo financiero eso cambia la naturaleza del suelo: en una fotovoltaica es una
variable que se negocia con palanca detrás; en un BESS greenfield es una condición previa.
Si el propietario dice que no, el proyecto se mueve o muere.
"""

import pytest

from grid_core.finanzas.expropiacion import (
    asimetria, plazo_de, puede_expropiar, que_no_se_puede_expropiar,
    umbral_de_acuerdo, valoracion,
)


# ---------------------------------------------------------------------------
# Quién puede expropiar y quién no
# ---------------------------------------------------------------------------

def test_una_fotovoltaica_puede_expropiar():
    assert puede_expropiar("FV").puede is True


def test_un_almacenamiento_stand_alone_NO_puede_expropiar():
    """El hallazgo. Sin utilidad pública, el suelo es condición previa, no variable."""
    r = puede_expropiar("BESS")

    assert r.puede is False
    assert "condición previa" in r.nota or "condicion previa" in r.nota


def test_el_bombeo_hidraulico_si_puede():
    """Es la única tecnología de almacenamiento a la que se le dio."""
    assert puede_expropiar("BOMBEO").puede is True


def test_el_hibridado_es_una_laguna_y_se_dice_asi():
    """Ni sí ni no: la ley estatal no lo resuelve. Inventar la respuesta sería peor."""
    r = puede_expropiar("BESS_HIB")

    assert r.puede is None
    assert "laguna" in r.nota.lower()


def test_una_linea_de_evacuacion_puede():
    assert puede_expropiar("LINEA").puede is True


def test_una_linea_directa_no_puede():
    assert puede_expropiar("LINEA_DIRECTA").puede is False


# ---------------------------------------------------------------------------
# El umbral de acuerdos previos: la expropiación ya no es la primera carta
# ---------------------------------------------------------------------------

def test_hay_que_tener_la_mitad_de_la_superficie_antes_de_pedirla():
    u = umbral_de_acuerdo(tecnologia="FV")

    assert u["pct_superficie"] == 50


def test_al_bombeo_le_piden_menos():
    assert umbral_de_acuerdo(tecnologia="BOMBEO")["pct_superficie"] == 25


def test_cataluna_pide_mucho_mas_que_el_estado():
    u = umbral_de_acuerdo(tecnologia="FV", comunidad="Cataluña")

    assert u["pct_superficie"] == 85


def test_castilla_y_leon_es_mas_dura_aunque_el_porcentaje_coincida():
    """Exige el 50% de las FINCAS además de la superficie."""
    u = umbral_de_acuerdo(tecnologia="FV", comunidad="Castilla y León")

    assert u["pct_fincas"] == 50


def test_una_comunidad_sin_umbral_propio_cae_en_el_estatal():
    assert umbral_de_acuerdo(tecnologia="FV", comunidad="Extremadura")["pct_superficie"] == 50


def test_quedarse_por_debajo_del_umbral_deja_al_promotor_sin_puerta():
    """La única vía para superarlo depende de una figura sin procedimiento publicado."""
    u = umbral_de_acuerdo(tecnologia="FV")

    assert "sin procedimiento" in u["si_no_se_alcanza"] or "no tiene puerta" in u["si_no_se_alcanza"]


# ---------------------------------------------------------------------------
# Los plazos y su asimetría
# ---------------------------------------------------------------------------

def test_la_utilidad_publica_se_resuelve_en_seis_meses():
    assert plazo_de("Resolución de la utilidad pública")["meses"] == 6


def test_el_jurado_de_expropiacion_no_tiene_plazo_legal():
    """Es lo que convierte el justiprecio en un pasivo abierto."""
    p = plazo_de("Resolución del Jurado de Expropiación")

    assert p["meses"] is None
    assert "NO EXISTE PLAZO LEGAL" in p["nota"]


def test_se_avisa_de_la_asimetria_entre_ocupar_y_pagar():
    a = asimetria()

    assert "rápida" in a["titulo"] and "lent" in a["titulo"]


# ---------------------------------------------------------------------------
# La valoración
# ---------------------------------------------------------------------------

def test_el_factor_de_localizacion_tiene_techo():
    assert valoracion()["factor_de_localizacion_maximo"] == 2.0


def test_el_premio_de_afeccion_es_del_cinco_por_ciento():
    assert valoracion()["premio_de_afeccion_pct"] == 5


def test_una_finca_arrendada_cuesta_propietario_mas_arrendatario():
    """El justiprecio del propietario no se minora por lo que cobre el arrendatario."""
    assert "MÁS arrendatario" in valoracion()["arrendatarios"]


def test_no_se_inventa_ningun_porcentaje_de_servidumbre_de_vuelo():
    """Circulan cifras del 50, 75 y 90%. No se leyó ninguna sentencia: no se citan."""
    assert "No se cita ningún porcentaje" in valoracion()["sin_verificar"]


# ---------------------------------------------------------------------------
# Lo que queda fuera del alcance de la expropiación
# ---------------------------------------------------------------------------

def test_no_se_puede_expropiar_sobre_viviendas_y_sus_huertos():
    supuestos = " ".join(s["supuesto"] for s in que_no_se_puede_expropiar())

    assert "media hectárea" in supuestos


def test_cada_exclusion_lleva_su_norma():
    for s in que_no_se_puede_expropiar():
        assert s["norma"] and s["articulo"]


def test_una_tecnologia_desconocida_revienta():
    with pytest.raises(KeyError):
        puede_expropiar("NUCLEAR")
