"""De superficie implantable a potencia instalable: el eslabón que faltaba.

El sistema ya sabía cuánta superficie hay libre de restricciones. Lo que no sabía es qué
significa eso en megavatios, que es la pregunta con la que empieza cualquier conversación
de inversión.

Dos parámetros los pone el usuario, y son suyos a propósito:

- **El radio de búsqueda.** Hasta dónde está dispuesto a irse del punto de conexión. Es una
  decisión económica (línea de evacuación) y de gestión (tratar con más propietarios), no
  un valor técnico que podamos fijar nosotros.
- **El porcentaje de ocupación.** Qué parte de la superficie disponible cree que puede usar
  de verdad. Nadie ocupa el 100% de nada: hay caminos, retranqueos, sombras, servidumbres.

El ratio de hectáreas por megavatio NO lo pone el usuario: sale del catálogo de tecnologías
que ya tiene el sistema. Dejarlo abierto invitaría a inflar la potencia con un número
optimista, que es exactamente la clase de dato que no debe poder tocarse desde fuera.
"""

import pytest

from grid_core.analisis.instalable import (
    potencia_instalable_mw, superficie_para,
)


# ---------------------------------------------------------------------------
# La conversión básica
# ---------------------------------------------------------------------------

def test_una_hectarea_da_una_potencia_que_depende_de_la_tecnologia():
    fv = potencia_instalable_mw(superficie_ha=100, tecnologia="FV")
    eol = potencia_instalable_mw(superficie_ha=100, tecnologia="EOL")

    assert fv != eol


def test_el_doble_de_superficie_da_el_doble_de_potencia():
    una = potencia_instalable_mw(superficie_ha=50, tecnologia="FV")
    dos = potencia_instalable_mw(superficie_ha=100, tecnologia="FV")

    assert dos == pytest.approx(una * 2)


def test_es_la_inversa_de_la_superficie_necesaria():
    """Si 20 MW piden X hectáreas, X hectáreas dan 20 MW... con ocupación plena.

    La ocupación es un descuento ADICIONAL sobre la superficie disponible, no la geometría
    interna de la planta: esa ya va dentro del ratio del catálogo. Confundirlas descontaría
    dos veces lo mismo y daría potencias bajas con aspecto de prudencia.
    """
    from grid_core.analisis.tecnologias import superficie_necesaria_ha

    necesarias = superficie_necesaria_ha("FV", 20.0)

    assert potencia_instalable_mw(
        superficie_ha=necesarias, tecnologia="FV", ocupacion=1.0
    ) == pytest.approx(20.0)


# ---------------------------------------------------------------------------
# El porcentaje de ocupación, que pone el usuario
# ---------------------------------------------------------------------------

def test_ocupar_la_mitad_da_la_mitad_de_potencia():
    completa = potencia_instalable_mw(superficie_ha=100, tecnologia="FV", ocupacion=1.0)
    mitad = potencia_instalable_mw(superficie_ha=100, tecnologia="FV", ocupacion=0.5)

    assert mitad == pytest.approx(completa / 2)


def test_por_defecto_no_se_ocupa_el_cien_por_cien():
    """Nadie ocupa una parcela entera: hay caminos, retranqueos, sombras y servidumbres."""
    por_defecto = potencia_instalable_mw(superficie_ha=100, tecnologia="FV")
    completa = potencia_instalable_mw(superficie_ha=100, tecnologia="FV", ocupacion=1.0)

    assert por_defecto < completa


def test_una_ocupacion_imposible_revienta():
    """Ocupar el 150% de una parcela no es optimismo: es un error de quien lo pide."""
    with pytest.raises(ValueError):
        potencia_instalable_mw(superficie_ha=100, tecnologia="FV", ocupacion=1.5)


def test_una_ocupacion_negativa_revienta():
    with pytest.raises(ValueError):
        potencia_instalable_mw(superficie_ha=100, tecnologia="FV", ocupacion=-0.1)


def test_sin_superficie_no_hay_potencia():
    assert potencia_instalable_mw(superficie_ha=0, tecnologia="FV") == 0


# ---------------------------------------------------------------------------
# Lo que el usuario NO puede tocar
# ---------------------------------------------------------------------------

def test_el_ratio_de_hectareas_por_megavatio_sale_del_catalogo():
    """Dejarlo abierto invitaría a inflar la potencia con un número optimista."""
    import inspect

    firma = inspect.signature(potencia_instalable_mw)

    assert "ha_por_mw" not in firma.parameters


def test_una_tecnologia_desconocida_revienta():
    with pytest.raises(KeyError):
        potencia_instalable_mw(superficie_ha=100, tecnologia="FUSION")


# ---------------------------------------------------------------------------
# La vuelta: cuánta superficie hace falta para una potencia objetivo
# ---------------------------------------------------------------------------

def test_se_puede_preguntar_al_reves():
    """«Quiero 30 MW, ¿cuánta superficie necesito con mi ocupación?»"""
    hectareas = superficie_para(potencia_mw=30, tecnologia="FV", ocupacion=0.5)

    assert potencia_instalable_mw(superficie_ha=hectareas, tecnologia="FV",
                                  ocupacion=0.5) == pytest.approx(30.0)


def test_ocupar_menos_exige_mas_superficie():
    holgada = superficie_para(potencia_mw=30, tecnologia="FV", ocupacion=0.4)
    apretada = superficie_para(potencia_mw=30, tecnologia="FV", ocupacion=0.8)

    assert holgada > apretada
