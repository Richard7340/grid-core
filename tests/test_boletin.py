import pytest

from grid_core.calidad.boletin import emitir_boletin
from grid_core.dominio import Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_subestaciones


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    guardar_subestaciones(conn, [
        Subestacion(id="OK", distribuidora="R1-001", nombre="BUENA",
                    provincia="Sevilla", ccaa="Andalucía", lat=37.4, lon=-6.0),
        Subestacion(id="SIN_GEO", distribuidora="R1-001", nombre="SIN GEO",
                    provincia="Sevilla", ccaa="Andalucía"),
        Subestacion(id="SIN_CCAA", distribuidora="R1-299", nombre="SIN CCAA",
                    provincia="Écija", lat=37.5, lon=-5.1),
    ])
    yield conn
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()


@pytest.mark.db
def test_cuenta_las_que_no_tienen_geometria(bd):
    boletin = emitir_boletin(bd)

    assert boletin.total == 3
    assert boletin.sin_coordenadas == 1
    assert boletin.sin_ccaa == 1


@pytest.mark.db
def test_calcula_el_porcentaje_de_cobertura(bd):
    boletin = emitir_boletin(bd)

    assert round(boletin.cobertura_coordenadas, 2) == 66.67


@pytest.mark.db
def test_desglosa_por_distribuidora(bd):
    boletin = emitir_boletin(bd)

    assert boletin.por_distribuidora["R1-001"] == 2
    assert boletin.por_distribuidora["R1-299"] == 1


@pytest.mark.db
def test_se_puede_leer_como_texto(bd):
    texto = emitir_boletin(bd).como_texto()

    assert "3 subestaciones" in texto
    assert "sin coordenadas" in texto
