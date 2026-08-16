"""Clasificación urbanística del suelo alrededor de un punto de conexión.

Estar libre de Red Natura no significa que se pueda construir. Los mejores nudos por
capacidad están en Barcelona y Valencia, con miles de hectáreas sin afección ambiental
que son ciudad. Sin la clasificación del suelo, el sistema los daría por implantables.

Cada tecnología quiere una clase distinta: un parque va a suelo no urbanizable, un centro
de datos a urbanizable o industrial. Por eso no hay un "suelo bueno" único.
"""

import pytest

from grid_core.analisis.clases_suelo import (
    CLASES_ADMISIBLES,
    clase_normalizada,
    superficie_admisible,
)


def test_las_clases_del_siu_se_normalizan():
    assert clase_normalizada("SUELO NO URBANIZABLE") == "no_urbanizable"
    assert clase_normalizada("SUELO URBANO NO CONSOLIDADO") == "urbano"
    assert clase_normalizada("SUELO URBANIZABLE DELIMITADO O SECTORIZADO") == "urbanizable"


def test_una_clase_desconocida_no_se_da_por_buena():
    """Si el SIU cambia sus etiquetas, mejor no clasificar que clasificar mal."""
    assert clase_normalizada("ALGO NUEVO QUE NO CONOCEMOS") == "desconocida"


def test_un_parque_solar_va_a_suelo_no_urbanizable():
    assert "no_urbanizable" in CLASES_ADMISIBLES["FV"]
    assert "urbano" not in CLASES_ADMISIBLES["FV"]


def test_un_centro_de_datos_no_va_a_suelo_rustico():
    """Necesita suelo urbanizable o industrial, con sus servicios."""
    assert "urbanizable" in CLASES_ADMISIBLES["DC"]
    assert "no_urbanizable" not in CLASES_ADMISIBLES["DC"]


def test_la_superficie_admisible_solo_suma_las_clases_validas():
    por_clase = {"no_urbanizable": 500.0, "urbano": 300.0, "urbanizable": 200.0}

    assert superficie_admisible("FV", por_clase) == pytest.approx(500.0)
    assert superficie_admisible("DC", por_clase) == pytest.approx(200.0)


def test_el_suelo_desconocido_no_se_cuenta_como_admisible():
    """Contarlo sería dar por bueno lo que no se ha podido clasificar."""
    por_clase = {"no_urbanizable": 100.0, "desconocida": 900.0}

    assert superficie_admisible("FV", por_clase) == pytest.approx(100.0)


def test_sin_ninguna_clase_admisible_el_resultado_es_cero_no_un_error():
    assert superficie_admisible("FV", {"urbano": 500.0}) == 0.0


def test_las_superficies_deben_venir_recortadas_al_anillo():
    """Recordatorio de un error real: el WFS del SIU devuelve polígonos municipales
    enteros, y sumarlos sin recortar daba 84.642 ha para un anillo de 5 km que tiene
    7.853. La función no puede detectarlo, pero la documentación lo advierte."""
    import inspect

    from grid_core.analisis import clases_suelo

    doc = inspect.getdoc(clases_suelo.superficie_admisible)
    assert "recortad" in doc.lower()
