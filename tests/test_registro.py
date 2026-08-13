import pytest

from grid_core.ingesta.registro import anotar_carga, ultima_carga
from grid_core.migraciones import aplicar_esquema


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    return conn


@pytest.mark.db
def test_anota_una_carga_y_devuelve_su_id(bd):
    carga_id = anotar_carga(
        bd, fuente="R1-299", periodo="2026-08", fichero="x.csv",
        sha256="abc", filas=12, estado="ok",
    )

    assert isinstance(carga_id, int)


@pytest.mark.db
def test_recupera_la_ultima_carga_de_una_fuente(bd):
    anotar_carga(bd, fuente="R1-299", periodo="2026-07", fichero="a.csv",
                 sha256="a", filas=10, estado="ok")
    anotar_carga(bd, fuente="R1-299", periodo="2026-08", fichero="b.csv",
                 sha256="b", filas=12, estado="ok")

    ultima = ultima_carga(bd, "R1-299")

    assert ultima["periodo"] == "2026-08"
    assert ultima["filas"] == 12


@pytest.mark.db
def test_no_hay_ultima_carga_si_la_fuente_es_nueva(bd):
    assert ultima_carga(bd, "R1-INEXISTENTE") is None


@pytest.mark.db
def test_guarda_las_incidencias(bd):
    anotar_carga(bd, fuente="R1-002", periodo="2026-08", fichero="c.csv",
                 sha256="c", filas=5, estado="ok",
                 incidencias=["3 filas sin ubicar"])

    assert ultima_carga(bd, "R1-002")["incidencias"] == ["3 filas sin ubicar"]


@pytest.mark.db
def test_el_mismo_fichero_dos_veces_no_duplica_la_anotacion(bd):
    primero = anotar_carga(bd, fuente="R1-299", periodo="2026-08", fichero="x.csv",
                           sha256="igual", filas=12, estado="ok")
    segundo = anotar_carga(bd, fuente="R1-299", periodo="2026-08", fichero="x.csv",
                           sha256="igual", filas=12, estado="ok")

    assert primero == segundo
