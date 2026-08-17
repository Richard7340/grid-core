"""Un mismo sitio, un mismo nombre.

Cada distribuidora nombra las comunidades a su manera: i-DE escribe "Catalunya", otra
escribe "Cataluña", una tercera abrevia "C.León". En la base conviven veinte nombres para
diecisiete comunidades, y eso rompe el producto en silencio: quien filtre por "Cataluña"
ve dos subestaciones en vez de trescientas cincuenta y nueve.

Peor todavía es el cruce con la normativa, que usa los nombres oficiales cortos: un nudo
guardado como "Comunidad de Madrid" no encontraría nunca la legislación de "Madrid", y el
sistema respondería "no hay normativa cargada" sin que nadie sospeche nada.

Todos los casos de este fichero salen de la base real.
"""

import pytest

from grid_core.comunidades import CANONICAS, canonica, sin_reconocer


def test_las_variantes_de_cataluna_acaban_en_el_mismo_sitio():
    assert canonica("Catalunya") == "Cataluña"
    assert canonica("Cataluña") == "Cataluña"


def test_las_abreviaturas_de_las_castillas_se_reconocen():
    assert canonica("C.León") == "Castilla y León"
    assert canonica("C.La Mancha") == "Castilla-La Mancha"


def test_los_nombres_largos_se_acortan_al_oficial_de_la_normativa():
    """La normativa dice 'Madrid'; la red dice 'Comunidad de Madrid'. Sin esto no cruzan."""
    assert canonica("Comunidad de Madrid") == "Madrid"
    assert canonica("Región de Murcia") == "Murcia"


def test_los_nombres_en_lengua_propia_se_reconocen():
    assert canonica("Illes Balears") == "Islas Baleares"


def test_da_igual_como_venga_escrito():
    """Mayúsculas, acentos y espacios de más no deberían partir un dato en dos."""
    for variante in ("  cataluña ", "CATALUNYA", "Catalunya"):
        assert canonica(variante) == "Cataluña"


def test_toda_canonica_se_reconoce_a_si_misma():
    for nombre in CANONICAS:
        assert canonica(nombre) == nombre


def test_un_nombre_desconocido_no_se_adivina():
    """Asignarlo a la más parecida metería datos en una comunidad que no es."""
    with pytest.raises(KeyError, match="Ruritania"):
        canonica("Ruritania")


def test_se_puede_preguntar_sin_que_reviente():
    assert sin_reconocer(["Catalunya", "Ruritania", "Madrid"]) == ["Ruritania"]


def test_las_diecisiete_estan_y_no_hay_mas():
    assert len(CANONICAS) == 17


def test_los_nombres_canonicos_son_los_mismos_que_usa_la_normativa():
    """Si estas dos listas se separan, el cruce falla en silencio."""
    from grid_core.tramitacion.autonomica import COMUNIDADES

    assert set(CANONICAS) == set(COMUNIDADES)
