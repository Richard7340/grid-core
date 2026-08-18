from pathlib import Path

import pytest

from grid_core.comandos.migrar_master import migrar
from grid_core.migraciones import aplicar_esquema

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"
FIXTURE_COLGANTE = Path(__file__).parent / "fixtures" / "master_v22_nudo_colgante.json"


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE red.capacidad, red.capacidad_rdt, red.margen_criterio_rdt, "
            "red.subestacion, red.nudo_rdt, red.carga CASCADE"
        )
    conn.commit()
    yield conn
    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE red.capacidad, red.capacidad_rdt, red.margen_criterio_rdt, "
            "red.subestacion, red.nudo_rdt, red.carga CASCADE"
        )
    conn.commit()


@pytest.mark.db
def test_migra_entidades_y_capacidad(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.subestaciones == 2
    assert resumen.nudos == 1
    # Solo cuenta la capacidad de las subestaciones (rdd): gen + dem. La capacidad
    # del nudo de transporte AIALA 220 en este fixture trae un esquema que no es el
    # real de REE (capacidad[periodo] en vez de capacidad[servicio][periodo]), así
    # que ya no se cuela aquí; queda como "no interpretada".
    assert resumen.capacidades == 2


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


@pytest.mark.db
def test_no_se_atraganta_con_un_nudo_que_no_existe(bd):
    """El master real declara nudos que no están en `nudos_rdt` (1.127 subestaciones).

    Son nudos de transporte que la distribuidora nombra pero que REE no publica en su
    lista de capacidad. La clave ajena no los admite, así que la referencia se guarda
    como texto declarado y el enlace queda a NULL. Nada se pierde y el hueco se cuenta.
    """
    resumen = migrar(bd, FIXTURE_COLGANTE)

    assert resumen.referencias_huerfanas == 1

    with bd.cursor() as cur:
        cur.execute(
            "SELECT nudo_rdt_id, nudo_rdt_declarado FROM red.subestacion "
            "WHERE id = 'R1299_COLGANTE'"
        )
        assert cur.fetchone() == (None, "FANTASMA 400")

        cur.execute(
            "SELECT nudo_rdt_id, nudo_rdt_declarado FROM red.subestacion "
            "WHERE id = 'R1001_25740000'"
        )
        assert cur.fetchone() == ("AIALA 220", "AIALA 220")


def test_las_coordenadas_que_no_se_pueden_reparar_se_cuentan():
    """Antes se tragaban con un `pass` y la subestación desaparecía del mapa en silencio.

    Es el mismo patrón que perdió cuatro provincias en el ATOM de Catastro y 197 nudos en
    el cruce de nombres de comunidad: un dato que se cae sin ruido. Contarlo no arregla el
    huso desconocido, pero evita que la ausencia se lea como inexistencia.
    """
    from grid_core.comandos.migrar_master import Resumen

    assert "coordenadas_sin_reparar" in Resumen.__dataclass_fields__
