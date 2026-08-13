from pathlib import Path

import pytest

from grid_core.comandos.migrar_master import migrar
from grid_core.migraciones import aplicar_esquema

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    yield conn
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()


@pytest.mark.db
def test_migra_entidades_y_capacidad(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.subestaciones == 2
    assert resumen.nudos == 1
    assert resumen.capacidades == 3


@pytest.mark.db
def test_repara_las_coordenadas_que_faltan(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.coordenadas_reparadas == 1

    with bd.cursor() as cur:
        cur.execute("SELECT ST_Y(geom) FROM red.subestacion WHERE id = 'R1299_SINCOORD'")
        lat = cur.fetchone()[0]

    assert 37.0 < lat < 38.5


@pytest.mark.db
def test_repara_la_ccaa_que_falta(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.ccaa_reparadas == 2

    with bd.cursor() as cur:
        cur.execute("SELECT ccaa FROM red.subestacion WHERE id = 'R1001_25740000'")
        assert cur.fetchone()[0] == "País Vasco"


@pytest.mark.db
def test_el_boletin_sale_limpio_tras_reparar(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.boletin.sin_coordenadas == 0
