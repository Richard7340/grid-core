from pathlib import Path

import pytest

from grid_core.ingesta.fuentes import FUENTES
from grid_core.ingesta.motor import ingerir_fichero
from grid_core.migraciones import aplicar_esquema

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    return conn


def test_las_dos_fuentes_estan_declaradas():
    assert set(FUENTES) == {"R1-299", "R1-002"}
    assert FUENTES["R1-299"].nombre == "e-distribución"


@pytest.mark.db
def test_ingiere_un_fichero_de_e_distribucion(bd):
    resumen = ingerir_fichero(
        bd,
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    assert resumen.subestaciones == 12
    assert resumen.capacidades == 12
    assert resumen.estado == "ok"

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion WHERE distribuidora = 'R1-299'")
        assert cur.fetchone()[0] == 12


@pytest.mark.db
def test_ingiere_ufd_pese_a_su_formato_distinto(bd):
    resumen = ingerir_fichero(
        bd,
        fuente=FUENTES["R1-002"],
        contenido=(FIXTURES / "ufd_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_01_R1-002_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    assert resumen.subestaciones == 12
    assert resumen.estado == "ok"


@pytest.mark.db
def test_las_dos_distribuidoras_conviven_en_el_mismo_periodo(bd):
    """Este es el caso que puede chocar: dos fuentes distintas, el mismo mes."""
    ingerir_fichero(
        bd, fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="a.csv", periodo="2026-08", servicio="gen",
    )
    resumen = ingerir_fichero(
        bd, fuente=FUENTES["R1-002"],
        contenido=(FIXTURES / "ufd_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="b.csv", periodo="2026-08", servicio="gen",
    )

    assert resumen.estado == "ok"
    assert resumen.capacidades == 12

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad WHERE periodo = '2026-08'")
        assert cur.fetchone()[0] == 24


@pytest.mark.db
def test_deja_constancia_en_el_registro_de_cargas(bd):
    ingerir_fichero(
        bd,
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    with bd.cursor() as cur:
        cur.execute("SELECT fuente, filas, estado FROM red.carga")
        assert cur.fetchone() == ("R1-299", 12, "ok")
