from pathlib import Path

import pytest

from grid_core.dominio import CapacidadRdt, MargenCriterioRdt, NudoRdt
from grid_core.migraciones import aplicar_esquema
from grid_core.origen.master_v22 import leer_master
from grid_core.repositorio import guardar_capacidad_rdt, guardar_criterios_rdt, guardar_nudos

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_nudo_ree.json"


def test_lee_los_dos_servicios_del_nudo():
    lote = leer_master(FIXTURE)

    servicios = sorted(c.servicio for c in lote.capacidades_rdt)
    assert servicios == ["almacenamiento", "generacion"]


def test_lee_el_margen_y_su_limitante():
    lote = leer_master(FIXTURE)
    gen = [c for c in lote.capacidades_rdt if c.servicio == "generacion"][0]

    assert gen.nudo_id == "ABADES 400"
    assert gen.periodo == "2025-12"
    assert gen.margen_mges_mw == 549.0
    assert gen.margen_mpe_mw == 317.0
    assert gen.limitante_mges is not None


def test_lee_lo_otorgado():
    lote = leer_master(FIXTURE)
    gen = [c for c in lote.capacidades_rdt if c.servicio == "generacion"][0]

    assert gen.otorgada_mw == 357.0


def test_lee_los_margenes_por_criterio():
    lote = leer_master(FIXTURE)

    assert len(lote.criterios_rdt) == 1
    crit = lote.criterios_rdt[0]
    assert crit.nudo_id == "ABADES 400"
    assert crit.wscr_mw is not None
    assert crit.dinamico_mw is not None


def test_ya_no_queda_capacidad_sin_interpretar():
    lote = leer_master(FIXTURE)

    assert lote.nudos_con_capacidad_no_interpretada == 0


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
def test_guarda_la_capacidad_de_transporte(bd):
    guardar_nudos(bd, [NudoRdt(id="ABADES 400", nombre="ABADES 400")])

    filas = guardar_capacidad_rdt(bd, [
        CapacidadRdt(nudo_id="ABADES 400", periodo="2025-12", servicio="generacion",
                     margen_mges_mw=549.0, margen_mpe_mw=317.0),
    ])

    assert filas == 1
    with bd.cursor() as cur:
        cur.execute(
            "SELECT margen_mges_mw FROM red.capacidad_rdt "
            "WHERE nudo_id = 'ABADES 400' AND servicio = 'generacion'"
        )
        assert cur.fetchone()[0] == 549.0


@pytest.mark.db
def test_reguardar_el_mismo_periodo_esta_protegido(bd):
    """El histórico de transporte tiene la misma garantía que el de distribución."""
    from grid_core.repositorio import PeriodoYaCargado

    guardar_nudos(bd, [NudoRdt(id="ABADES 400", nombre="ABADES 400")])
    cap = CapacidadRdt(nudo_id="ABADES 400", periodo="2025-12", servicio="generacion",
                        margen_mges_mw=549.0)

    guardar_capacidad_rdt(bd, [cap])
    with pytest.raises(PeriodoYaCargado):
        guardar_capacidad_rdt(bd, [cap])

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad_rdt")
        assert cur.fetchone()[0] == 1


@pytest.mark.db
def test_guardar_capacidad_rdt_salta_nudo_inexistente(bd):
    filas = guardar_capacidad_rdt(bd, [
        CapacidadRdt(nudo_id="FANTASMA 400", periodo="2025-12", servicio="generacion"),
    ])

    assert filas == 0
    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad_rdt")
        assert cur.fetchone()[0] == 0


@pytest.mark.db
def test_guarda_los_criterios(bd):
    guardar_nudos(bd, [NudoRdt(id="ABADES 400", nombre="ABADES 400")])

    filas = guardar_criterios_rdt(bd, [
        MargenCriterioRdt(nudo_id="ABADES 400", periodo="2025-12", wscr_mw=317.0),
    ])

    assert filas == 1
    with bd.cursor() as cur:
        cur.execute(
            "SELECT wscr_mw FROM red.margen_criterio_rdt WHERE nudo_id = 'ABADES 400'"
        )
        assert cur.fetchone()[0] == 317.0


@pytest.mark.db
def test_guardar_criterios_dos_veces_no_duplica(bd):
    guardar_nudos(bd, [NudoRdt(id="ABADES 400", nombre="ABADES 400")])
    crit = MargenCriterioRdt(nudo_id="ABADES 400", periodo="2025-12", wscr_mw=317.0)

    guardar_criterios_rdt(bd, [crit])
    guardar_criterios_rdt(bd, [crit])

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.margen_criterio_rdt")
        assert cur.fetchone()[0] == 1


@pytest.mark.db
def test_guardar_criterios_rdt_salta_nudo_inexistente(bd):
    filas = guardar_criterios_rdt(bd, [
        MargenCriterioRdt(nudo_id="FANTASMA 400", periodo="2025-12"),
    ])

    assert filas == 0
    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.margen_criterio_rdt")
        assert cur.fetchone()[0] == 0


@pytest.mark.db
def test_el_historico_de_transporte_tambien_esta_protegido(conn):
    """La misma garantía que la red de distribución: un periodo cargado no se pisa.

    Sin esto, recargar transporte destruía el histórico en silencio mientras el de
    distribución sí estaba protegido. Una incoherencia así es peor que no tener
    protección, porque genera confianza falsa.
    """
    from grid_core.repositorio import PeriodoYaCargado, guardar_capacidad_rdt

    aplicar_esquema(conn)
    guardar_nudos(conn, [NudoRdt(id="N1", nombre="N1")])
    cap = CapacidadRdt(nudo_id="N1", periodo="2026-08", servicio="generacion",
                       margen_mges_mw=100.0)
    guardar_capacidad_rdt(conn, [cap])

    with pytest.raises(PeriodoYaCargado):
        guardar_capacidad_rdt(conn, [cap])

    with conn.cursor() as cur:
        cur.execute("SELECT margen_mges_mw FROM red.capacidad_rdt WHERE nudo_id='N1'")
        assert float(cur.fetchone()[0]) == 100.0


@pytest.mark.db
def test_el_transporte_se_puede_rehacer_a_conciencia(conn):
    from grid_core.repositorio import guardar_capacidad_rdt

    aplicar_esquema(conn)
    guardar_nudos(conn, [NudoRdt(id="N1", nombre="N1")])
    guardar_capacidad_rdt(conn, [CapacidadRdt(nudo_id="N1", periodo="2026-08",
                                              servicio="generacion", margen_mges_mw=100.0)])
    guardar_capacidad_rdt(conn, [CapacidadRdt(nudo_id="N1", periodo="2026-08",
                                              servicio="generacion", margen_mges_mw=250.0)],
                          rehacer=True)

    with conn.cursor() as cur:
        cur.execute("SELECT margen_mges_mw FROM red.capacidad_rdt WHERE nudo_id='N1'")
        assert float(cur.fetchone()[0]) == 250.0
