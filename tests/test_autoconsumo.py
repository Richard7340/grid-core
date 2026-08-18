"""Qué consumos puede enganchar una instalación, y bajo qué régimen queda.

El autoconsumo es donde más desinformación circula, y el dato que más se repite mal es el
radio de proximidad: cambió seis veces desde 2019 y una de ellas fue una REVERSIÓN. El
RDL 7/2025 subió a 5.000 m en junio de 2025, el Congreso lo derogó en julio y se volvió a
2.000. Lo vigente hoy son 5.000 m, por el RDL 7/2026, este sí convalidado.

Dos cosas que este módulo tiene que dejar claras:

- **El criterio que más alcance da no es la distancia.** Compartir centro de transformación
  no tiene límite de metros NI de potencia. En un pueblo o en un polígono, eso llega más
  lejos que cualquier radio.

- **Lo que decide el régimen económico es la potencia, no la distancia.** El corte está en
  100 kW: por debajo hay compensación simplificada y no hay aval. Por encima, no.
"""

import pytest

from grid_core.autoconsumo.proximidad import (
    criterios_aplicables, criterio, criterios, distancia_maxima_util,
    lo_que_se_cuenta_mal, regimen_por_potencia, ventana_de_concurso,
)


# ---------------------------------------------------------------------------
# El radio: lo que de verdad está vigente
# ---------------------------------------------------------------------------

def test_el_radio_grande_son_cinco_mil_metros_no_dos_mil():
    """Los 2.000 m del RDL 20/2022 están caducados desde el 22/03/2026."""
    assert criterio("distancia_5000").distancia_max_m == 5000


def test_el_radio_grande_ya_admite_eolica():
    """Antes era solo fotovoltaica. Es uno de los tres candados que cayeron."""
    c = criterio("distancia_5000")

    assert "EOL" in c.tecnologias
    assert "FV" in c.tecnologias


def test_el_radio_grande_mantiene_el_tope_de_cinco_megavatios():
    assert criterio("distancia_5000").potencia_max_mw == 5


def test_los_quinientos_metros_siguen_valiendo_como_regla_general():
    """No quedan absorbidos por los 5.000: no tienen tope de potencia ni de tecnología."""
    c = criterio("distancia_500")

    assert c.potencia_max_mw is None
    assert c.tecnologias == []


def test_compartir_centro_de_transformacion_no_tiene_limite_de_distancia():
    """Es el criterio más potente y el más infravalorado."""
    c = criterio("mismo_centro_de_transformacion")

    assert c.distancia_max_m is None
    assert c.potencia_max_mw is None


def test_la_referencia_catastral_sigue_siendo_de_catorce_digitos():
    c = criterio("misma_referencia_catastral")

    assert "14" in c.nota
    assert c.distancia_max_m is None


# ---------------------------------------------------------------------------
# Qué criterio le sirve a un proyecto concreto
# ---------------------------------------------------------------------------

def test_una_fotovoltaica_de_tres_megavatios_alcanza_el_radio_grande():
    aplicables = criterios_aplicables(potencia_mw=3, tecnologia="FV")

    assert "distancia_5000" in aplicables


def test_una_fotovoltaica_de_ocho_megavatios_ya_no_alcanza_el_radio_grande():
    """El tope de 5 MW la deja fuera: le quedan 500 m, el CT o el catastro."""
    aplicables = criterios_aplicables(potencia_mw=8, tecnologia="FV")

    assert "distancia_5000" not in aplicables
    assert "distancia_500" in aplicables


def test_un_almacenamiento_no_entra_por_el_radio_grande():
    """El precepto nombra fotovoltaica y eólica. El almacenamiento no está."""
    assert "distancia_5000" not in criterios_aplicables(potencia_mw=3, tecnologia="BESS")


def test_al_almacenamiento_le_quedan_los_criterios_sin_tecnologia():
    aplicables = criterios_aplicables(potencia_mw=3, tecnologia="BESS")

    assert "distancia_500" in aplicables
    assert "mismo_centro_de_transformacion" in aplicables


def test_la_distancia_util_de_una_fotovoltaica_pequena_son_cinco_mil_metros():
    """Es el número que usa el buscador para trazar el buffer."""
    assert distancia_maxima_util(potencia_mw=3, tecnologia="FV") == 5000


def test_la_distancia_util_de_una_grande_baja_a_quinientos():
    assert distancia_maxima_util(potencia_mw=8, tecnologia="FV") == 500


# ---------------------------------------------------------------------------
# El régimen económico: lo decide la potencia
# ---------------------------------------------------------------------------

def test_por_debajo_de_cien_kilovatios_hay_compensacion_y_no_hay_aval():
    r = regimen_por_potencia(potencia_kw=50)

    assert r.compensacion_simplificada is True
    assert r.garantia_40_eur_kw is False


def test_al_pasar_de_cien_kilovatios_se_pierde_la_compensacion():
    r = regimen_por_potencia(potencia_kw=150)

    assert r.compensacion_simplificada is False
    assert r.autorizacion_administrativa is False


def test_al_pasar_de_quinientos_kilovatios_entra_la_tramitacion_completa():
    assert regimen_por_potencia(potencia_kw=600).autorizacion_administrativa is True


def test_los_cien_kilovatios_exactos_siguen_en_el_regimen_bueno():
    """El umbral legal dice 'no superior a 100 kW': el 100 exacto entra."""
    assert regimen_por_potencia(potencia_kw=100).compensacion_simplificada is True


# ---------------------------------------------------------------------------
# La ventana que caduca
# ---------------------------------------------------------------------------

def test_la_ventana_de_concurso_libera_el_diez_por_ciento():
    v = ventana_de_concurso()

    assert v["pct_capacidad_liberada"] == 10
    assert v["ratio_p1_sobre_generacion"] == 0.5


def test_la_ventana_de_concurso_tiene_fecha_de_caducidad():
    """Dura dos años. Sin la fecha, el dato se convierte en una promesa falsa."""
    assert ventana_de_concurso()["vigente_hasta"] == "2028-03-22"


def test_la_ventana_se_otorga_por_orden_de_llegada():
    assert "prelación" in ventana_de_concurso()["otorgamiento"]


# ---------------------------------------------------------------------------
# Lo que el mercado cuenta mal, escrito para poder desmentirlo
# ---------------------------------------------------------------------------

def test_se_avisa_de_que_el_autoconsumo_no_baja_el_termino_de_potencia():
    bulos = {b["bulo"] for b in lo_que_se_cuenta_mal()}

    assert any("término de potencia" in b or "potencia de la factura" in b for b in bulos)


def test_se_avisa_de_que_no_hay_exencion_estatal_de_licencia():
    realidades = " ".join(b["realidad"] for b in lo_que_se_cuenta_mal())

    assert "recarga" in realidades


def test_cada_desmentido_lleva_su_norma():
    for b in lo_que_se_cuenta_mal():
        assert b["norma"]


def test_cada_criterio_conserva_su_norma_y_su_articulo():
    """Un criterio sin norma detrás es una opinión."""
    for c in criterios():
        assert c.norma and c.articulo


@pytest.mark.parametrize("potencia", [0, -3])
def test_una_potencia_imposible_revienta(potencia):
    with pytest.raises(ValueError):
        criterios_aplicables(potencia_mw=potencia, tecnologia="FV")
