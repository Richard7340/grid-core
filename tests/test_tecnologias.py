"""Reglas de implantación por tecnología.

Lo que cambia de una tecnología a otra al buscar un nudo: cuánto suelo necesita por MW,
hasta dónde compensa alejarse de la subestación, y a qué tensión se conecta según su
potencia. Un BESS cabe en dos hectáreas y no se aleja; un parque fotovoltaico necesita
cien y puede permitirse kilómetros de línea.

Los valores son PARÁMETROS, no verdades: se declaran en una tabla, llevan la fuente de
dónde salen y se ajustan con la experiencia real de cada proyecto. El motor no cambia.
"""

import pytest

from grid_core.analisis.tecnologias import (
    TECNOLOGIAS,
    superficie_necesaria_ha,
    tension_de_conexion,
)


def test_estan_las_cinco_tecnologias_de_sparknes():
    assert set(TECNOLOGIAS) == {"FV", "EOL", "BESS", "DC", "H2"}


def test_cada_tecnologia_declara_de_donde_salen_sus_numeros():
    """Sin fuente, un parámetro es una opinión disfrazada de dato."""
    for nombre, tecnologia in TECNOLOGIAS.items():
        assert tecnologia.fuente, f"{nombre} no dice de dónde sale su ratio"


def test_la_fotovoltaica_necesita_mas_suelo_que_el_almacenamiento():
    """Es lo que cambia el radio de búsqueda: una necesita cien hectáreas y la otra dos."""
    assert TECNOLOGIAS["FV"].ha_por_mw > TECNOLOGIAS["BESS"].ha_por_mw * 5


def test_la_superficie_escala_con_la_potencia():
    fv = TECNOLOGIAS["FV"]

    assert superficie_necesaria_ha("FV", 50) == pytest.approx(50 * fv.ha_por_mw)


def test_una_tecnologia_desconocida_no_se_inventa():
    with pytest.raises(KeyError):
        superficie_necesaria_ha("FUSION", 100)


def test_la_tension_de_conexion_sube_con_la_potencia():
    """Nadie evacúa 200 MW en 20 kV. El escalón determina el coste de la subestación."""
    assert tension_de_conexion(5) < tension_de_conexion(50) < tension_de_conexion(200)


def test_las_potencias_pequenas_van_a_media_tension():
    assert tension_de_conexion(2) == 20.0


def test_las_potencias_grandes_van_a_transporte():
    assert tension_de_conexion(300) == 220.0


def test_el_radio_de_busqueda_es_mayor_donde_hace_falta_mas_suelo():
    """Un BESS no se aleja de la subestación; un parque eólico sí puede."""
    assert TECNOLOGIAS["EOL"].radio_max_m > TECNOLOGIAS["BESS"].radio_max_m


def test_cada_tecnologia_sabe_que_capas_le_bloquean():
    """Todas comparten las ambientales, pero no todas tienen los mismos condicionantes."""
    for tecnologia in TECNOLOGIAS.values():
        assert "red_natura_2000" in tecnologia.bloqueantes
        assert "espacios_naturales_protegidos" in tecnologia.bloqueantes


def test_el_hidrogeno_declara_que_necesita_agua():
    """Un electrolizador sin suministro de agua no es un proyecto, y eso no lo dice
    ninguna capa de restricciones."""
    assert any("agua" in r for r in TECNOLOGIAS["H2"].requisitos_propios)


def test_el_centro_de_datos_declara_que_consume_en_vez_de_generar():
    """Cambia la pregunta entera: se mira la capacidad de DEMANDA del nudo, no la de
    generación."""
    assert TECNOLOGIAS["DC"].servicio == "dem"
    assert TECNOLOGIAS["FV"].servicio == "gen"


def test_el_almacenamiento_mira_su_propia_capacidad():
    """REE publica margen de almacenamiento aparte del de generación, con criterio propio."""
    assert TECNOLOGIAS["BESS"].servicio == "almacenamiento"
