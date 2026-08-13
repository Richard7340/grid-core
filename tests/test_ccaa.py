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


def test_resuelve_grafias_bilingues_con_barra_no_listadas():
    """El master del INE usa formas con barra. La tabla de origen solo trae algunas
    (tiene 'valencia/valència' y 'araba/álava', pero no las de Alicante y Castellón).
    Resolver por cada lado de la barra cubre la clase entera del problema."""
    assert ccaa_de_provincia("Alicante/Alacant") == "Comunidad Valenciana"
    assert ccaa_de_provincia("Castellón/Castelló") == "Comunidad Valenciana"


def test_la_barra_no_inventa_comunidades():
    assert ccaa_de_provincia("Lisboa/Lisboa") is None
    assert ccaa_de_provincia("/") is None
