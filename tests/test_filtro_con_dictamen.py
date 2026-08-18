"""El filtro de nudos, enriquecido con el dictamen jurídico de cada uno.

Hasta ahora el filtro decidía por lo técnico y lo económico: capacidad, superficie,
distancia y rentabilidad. Ahora cada nudo llega además con lo que la ley dice de él.

La distinción que gobierna esta integración es la que evita tirar nudos buenos:

El dictamen NO descarta nudos, los enriquece. Se probó lo contrario contra datos reales y
tiraba 1.170 nudos de 1.371: que un almacenamiento no pueda expropiar obliga a cerrar el
suelo por acuerdo, no hace inviable el proyecto. Y una condición societaria viaja con el
promotor, no dice nada del sitio.

Lo que sí hace es señalar lo que hay que comprobar sobre el terreno, para que quien mira
el mapa sepa cuánta diligencia debida le espera en cada nudo.
"""

import pytest

from grid_core.motor.filtro import Candidato, filtrar
from grid_core.motor.parametros import Parametros


def _candidato(**kw):
    base = dict(
        id="N1", nombre="Nudo", provincia="Soria", ambito="rdt",
        capacidad_mw=100.0, superficie_libre_ha=200.0, distancia_nudo_m=500.0,
        bloqueantes_comprobados=True, tension_kv=45.0,
    )
    base.update(kw)
    return Candidato(**base)


def _parametros(tecnologia="FV"):
    return Parametros.base(tecnologia)


# ---------------------------------------------------------------------------
# El dictamen viaja con cada nudo
# ---------------------------------------------------------------------------

def test_cada_nudo_evaluado_trae_su_dictamen():
    r = filtrar([_candidato(comunidad="Aragón")], potencia_mw=20,
                parametros=_parametros())

    evaluados = r.viables + r.marginales + r.descartados + r.sin_determinar
    assert evaluados[0].dictamen is not None


def test_el_dictamen_trae_la_categoria_de_red_del_nudo():
    """Depende de la tensión del nudo, así que solo se sabe nudo a nudo."""
    r = filtrar([_candidato(comunidad="Aragón", tension_kv=132.0)],
                potencia_mw=20, parametros=_parametros())

    evaluados = r.viables + r.marginales + r.descartados + r.sin_determinar
    assert evaluados[0].dictamen.categoria_red == "D"


def test_sin_comunidad_no_hay_dictamen_pero_el_filtro_sigue_funcionando():
    """No romper lo que ya funciona: un nudo sin comunidad se evalúa igual."""
    r = filtrar([_candidato()], potencia_mw=20, parametros=_parametros())

    evaluados = r.viables + r.marginales + r.descartados + r.sin_determinar
    assert evaluados[0].dictamen is None
    assert len(evaluados) == 1


# ---------------------------------------------------------------------------
# Descartar por lo absoluto, alertar por lo demás
# ---------------------------------------------------------------------------

def test_no_poder_expropiar_no_descarta_el_nudo():
    """Obliga a cerrar el suelo por acuerdo, que es como se cierran casi todos."""
    r = filtrar([_candidato(comunidad="Aragón")], potencia_mw=20,
                parametros=_parametros(tecnologia="BESS"))

    assert not r.descartados


def test_pero_el_aviso_llega_a_quien_decide():
    """No descartar no es callarse: el dictamen lo lleva escrito."""
    r = filtrar([_candidato(comunidad="Aragón")], potencia_mw=20,
                parametros=_parametros(tecnologia="BESS"))

    evaluados = r.viables + r.marginales
    titulos = " ".join(a.titulo for a in evaluados[0].dictamen.avisos).lower()
    assert "expropiar" in titulos


def test_un_bloqueo_condicionado_NO_descarta():
    """La Rioja prohíbe en el paisaje del vino, no en toda La Rioja."""
    r = filtrar([_candidato(comunidad="La Rioja")], potencia_mw=20,
                parametros=_parametros(tecnologia="FV"))

    assert not r.descartados


def test_pero_queda_marcado_para_comprobarlo():
    r = filtrar([_candidato(comunidad="La Rioja")], potencia_mw=20,
                parametros=_parametros(tecnologia="FV"))

    evaluados = r.viables + r.marginales
    assert evaluados[0].dictamen.bloqueantes_a_comprobar


def test_el_resultado_cuenta_cuantos_hay_que_comprobar():
    """Quien mira el mapa tiene que saber cuánta diligencia debida le espera."""
    r = filtrar(
        [_candidato(id="A", comunidad="La Rioja"), _candidato(id="B", comunidad="Aragón")],
        potencia_mw=20, parametros=_parametros(tecnologia="FV"),
    )

    assert r.resumen()["con_alertas_juridicas"] >= 1


# ---------------------------------------------------------------------------
# Control del usuario sobre lo que ve
# ---------------------------------------------------------------------------

def test_se_pueden_pedir_solo_los_nudos_sin_alertas_juridicas():
    r = filtrar(
        [_candidato(id="A", comunidad="La Rioja"), _candidato(id="B", comunidad="Aragón")],
        potencia_mw=20, parametros=_parametros(tecnologia="FV"),
    )

    limpios = r.sin_alertas_juridicas()
    assert all(not e.dictamen.bloqueantes_a_comprobar for e in limpios)


def test_se_puede_desactivar_el_dictamen_sin_romper_nada():
    """Quien solo quiera lo técnico debe poder pedirlo: es su motor, no el nuestro."""
    r = filtrar([_candidato(comunidad="Aragón")], potencia_mw=20,
                parametros=_parametros(tecnologia="BESS"), con_dictamen=False)

    evaluados = r.viables + r.marginales
    assert evaluados[0].dictamen is None


def test_una_comunidad_sin_normativa_no_revienta_el_filtro_entero():
    """Un nudo mal etiquetado no puede tumbar la búsqueda: se marca y se sigue."""
    r = filtrar(
        [_candidato(id="A", comunidad="Baviera"), _candidato(id="B", comunidad="Aragón")],
        potencia_mw=20, parametros=_parametros(tecnologia="FV"),
    )

    todos = r.viables + r.marginales + r.descartados + r.sin_determinar
    assert len(todos) == 2
