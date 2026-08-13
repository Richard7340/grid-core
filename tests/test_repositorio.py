import pytest

from grid_core.dominio import NudoRdt, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import (
    guardar_nudos,
    guardar_subestaciones,
    contar_subestaciones,
)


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
def test_guarda_subestacion_con_geometria(bd):
    guardar_subestaciones(
        bd,
        [Subestacion(id="S1", distribuidora="R1-001", nombre="AIALA",
                     lat=43.083669, lon=-3.011056)],
    )

    with bd.cursor() as cur:
        cur.execute("SELECT ST_X(geom), ST_Y(geom) FROM red.subestacion WHERE id = 'S1'")
        lon, lat = cur.fetchone()

    assert round(lat, 6) == 43.083669
    assert round(lon, 6) == -3.011056


@pytest.mark.db
def test_guardar_dos_veces_no_duplica(bd):
    sub = Subestacion(id="S1", distribuidora="R1-001", nombre="AIALA")
    guardar_subestaciones(bd, [sub])
    guardar_subestaciones(bd, [sub])

    assert contar_subestaciones(bd) == 1


@pytest.mark.db
def test_subestacion_sin_coordenadas_guarda_geom_nula(bd):
    guardar_subestaciones(bd, [Subestacion(id="S2", distribuidora="R1-001", nombre="SIN")])

    with bd.cursor() as cur:
        cur.execute("SELECT geom FROM red.subestacion WHERE id = 'S2'")
        assert cur.fetchone()[0] is None


@pytest.mark.db
def test_guarda_nudo_de_transporte(bd):
    guardar_nudos(bd, [NudoRdt(id="AIALA 220", nombre="AIALA", tension_kv=220)])

    with bd.cursor() as cur:
        cur.execute("SELECT nombre FROM red.nudo_rdt WHERE id = 'AIALA 220'")
        assert cur.fetchone()[0] == "AIALA"
