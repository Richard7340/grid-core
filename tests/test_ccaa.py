from grid_core.calidad.ccaa import PROVINCIA_A_CCAA, ccaa_de_provincia


def test_resuelve_provincia_normal():
    assert ccaa_de_provincia("Sevilla") == "Andalucía"


def test_es_insensible_a_mayusculas_y_acentos():
    assert ccaa_de_provincia("cadiz") == "Andalucía"
    assert ccaa_de_provincia("CÁDIZ") == "Andalucía"


def test_resuelve_nombres_bilingues():
    assert ccaa_de_provincia("Araba/Álava") == "País Vasco"
    assert ccaa_de_provincia("A Coruña") == "Galicia"


def test_devuelve_none_si_no_la_conoce():
    assert ccaa_de_provincia("Lisboa") is None
    assert ccaa_de_provincia("") is None
    assert ccaa_de_provincia(None) is None


def test_la_tabla_cubre_las_provincias_de_espana():
    assert len(PROVINCIA_A_CCAA) >= 50
    assert len({v for v in PROVINCIA_A_CCAA.values()}) >= 17
