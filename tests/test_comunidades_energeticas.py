"""Qué figura sirve para montar una comunidad energética, y dónde tiene sentido.

Aquí la conclusión más útil es incómoda: **la figura que más se anuncia es la que peor está
regulada**. La comunidad ciudadana de energía existe en la ley española desde 2023, pero su
artículo empieza literalmente con «En los términos en los que reglamentariamente se
establezca» y ese reglamento no existe. El Gobierno se dio tres meses en marzo de 2026; el
plazo venció en junio y no se ha publicado.

Así que el módulo tiene que ser capaz de decir que no. Si solo listara figuras y ayudas
sería un folleto.
"""

import pytest

from grid_core.autoconsumo.comunidades import (
    ayudas, es_municipio_de_reto_demografico, figura, figura_recomendada,
    formas_juridicas, lo_que_se_confunde, normativa_de, pendiente_de_publicar,
)


# ---------------------------------------------------------------------------
# Las dos figuras y su diferencia real
# ---------------------------------------------------------------------------

def test_la_comunidad_de_renovables_es_la_operativa():
    """Tiene régimen legal completo y no depende de nada pendiente."""
    assert figura("CER").operativa is True


def test_la_comunidad_ciudadana_no_es_operativa_todavia():
    """Su artículo remite a un reglamento que no existe."""
    assert figura("CCE").operativa is False


def test_solo_la_de_renovables_exige_proximidad():
    """Es la diferencia estructural: la ciudadana puede ser de ámbito nacional."""
    assert figura("CER").exige_proximidad is True
    assert figura("CCE").exige_proximidad is False


def test_la_unica_cifra_de_proximidad_publicada_son_veinticinco_kilometros():
    c = figura("CER")

    assert c.proximidad_km == 25
    assert "ayudas" in c.proximidad_nota


def test_la_ciudadana_no_esta_limitada_a_renovables():
    assert figura("CCE").solo_renovables is False


# ---------------------------------------------------------------------------
# Qué figura recomendar según el caso
# ---------------------------------------------------------------------------

def test_para_un_pueblo_se_recomienda_la_de_renovables():
    r = figura_recomendada(contexto="rural")

    assert r["figura"] == "CER"


def test_en_poligono_con_grandes_industrias_la_de_renovables_esta_vedada():
    """Exige que los socios sean PYMES o entidades locales. Una gran industria no cabe."""
    r = figura_recomendada(contexto="poligono", hay_grandes_empresas=True)

    assert r["figura"] != "CER"
    assert "vedada" in r["motivo"].lower() or "no cabe" in r["motivo"].lower()


def test_pero_se_avisa_de_que_esa_alternativa_no_tiene_reglamento():
    """Es el nudo real: la figura que tocaría usar es la que no está desarrollada."""
    r = figura_recomendada(contexto="poligono", hay_grandes_empresas=True)

    assert r["operativa"] is False
    assert r["aviso"]


def test_en_poligono_de_pymes_si_sirve_la_de_renovables():
    r = figura_recomendada(contexto="poligono", hay_grandes_empresas=False)

    assert r["figura"] == "CER"


# ---------------------------------------------------------------------------
# Reto demográfico: la capa que se puede georreferenciar
# ---------------------------------------------------------------------------

def test_un_pueblo_de_tres_mil_habitantes_es_zona_de_reto_demografico():
    assert es_municipio_de_reto_demografico(habitantes=3000) is True


def test_una_ciudad_de_cincuenta_mil_no_lo_es():
    assert es_municipio_de_reto_demografico(habitantes=50000) is False


def test_un_municipio_no_urbano_de_quince_mil_lo_es_si_sus_nucleos_son_pequenos():
    """La definición tiene dos ramas, y la segunda se olvida siempre."""
    assert es_municipio_de_reto_demografico(
        habitantes=15000, es_urbano=False, habitantes_mayor_entidad=4000
    ) is True


def test_ese_mismo_municipio_no_lo_es_si_tiene_un_nucleo_grande():
    assert es_municipio_de_reto_demografico(
        habitantes=15000, es_urbano=False, habitantes_mayor_entidad=8000
    ) is False


def test_un_municipio_urbano_de_quince_mil_no_lo_es():
    assert es_municipio_de_reto_demografico(
        habitantes=15000, es_urbano=True, habitantes_mayor_entidad=4000
    ) is False


# ---------------------------------------------------------------------------
# Lo que aporta cada comunidad autónoma
# ---------------------------------------------------------------------------

def test_galicia_es_la_unica_con_regimen_urbanistico_para_poligonos():
    g = normativa_de("Galicia")

    assert g["poligono_industrial"] is True
    assert "zonas verdes" in g["que_aporta"]


def test_cataluna_permite_ceder_suelo_publico_sin_concurso():
    assert normativa_de("Cataluña")["suelo_publico"] == "directo"


def test_baleares_exige_concurso_aunque_reservado():
    assert normativa_de("Islas Baleares")["suelo_publico"] == "concurso_reservado"


def test_una_comunidad_sin_normativa_propia_devuelve_nada_en_vez_de_reventar():
    """No tener norma propia no es un error: es información."""
    assert normativa_de("Extremadura") is None


# ---------------------------------------------------------------------------
# Lo que falta y lo que se confunde
# ---------------------------------------------------------------------------

def test_el_reglamento_estatal_figura_como_incumplido():
    """El plazo venció en junio de 2026 y se verificó que no salió."""
    pendientes = pendiente_de_publicar()

    assert any(p["estado"] == "INCUMPLIDO" for p in pendientes)


def test_el_cupo_en_subastas_no_existe_todavia():
    estados = {a["programa"]: a["estado"] for a in ayudas()}

    assert estados["Cupo reservado en subastas de renovables"] == "no_existe"


def test_el_programa_de_ayudas_grande_esta_cerrado():
    estados = {a["programa"]: a["estado"] for a in ayudas()}

    assert estados["CE IMPLEMENTA"] == "cerrado"


def test_se_avisa_de_que_comunidad_y_autoconsumo_colectivo_no_son_lo_mismo():
    confusiones = " ".join(c["confusion"] for c in lo_que_se_confunde())

    assert "autoconsumo colectivo" in confusiones


def test_se_avisa_de_que_no_puede_suministrar_a_terceros_sin_mas():
    realidades = " ".join(c["realidad"] for c in lo_que_se_confunde())

    assert "comercializadora" in realidades


def test_la_comunidad_de_bienes_no_sirve():
    """Ambas figuras exigen entidad jurídica, y una comunidad de bienes no la tiene."""
    formas = {f["forma"]: f["sirve"] for f in formas_juridicas()}

    assert formas["comunidad_de_bienes"] is False
    assert formas["cooperativa"] is True


def test_cada_confusion_lleva_la_norma_que_la_desmiente():
    for c in lo_que_se_confunde():
        assert c["norma"]


def test_una_figura_desconocida_revienta():
    with pytest.raises(KeyError):
        figura("CEL")
