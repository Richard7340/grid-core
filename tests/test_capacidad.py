import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import (
    PeriodoYaCargado,
    guardar_capacidad,
    guardar_subestaciones,
    periodos_disponibles,
)


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    guardar_subestaciones(conn, [Subestacion(id="S1", distribuidora="R1-001", nombre="AIALA")])
    yield conn
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()


def _cap(periodo: str, disponible: float) -> Capacidad:
    return Capacidad(
        entidad_id="S1",
        entidad_tipo="rdd",
        periodo=periodo,
        servicio="gen",
        disponible_mw=disponible,
    )


@pytest.mark.db
def test_guarda_capacidad_de_un_periodo(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])

    assert periodos_disponibles(bd) == ["2025-12"]


@pytest.mark.db
def test_dos_periodos_conviven(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])
    guardar_capacidad(bd, [_cap("2026-01", 12.5)])

    assert periodos_disponibles(bd) == ["2025-12", "2026-01"]


@pytest.mark.db
def test_reescribir_un_periodo_esta_prohibido(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])

    with pytest.raises(PeriodoYaCargado) as error:
        guardar_capacidad(bd, [_cap("2025-12", 999.0)])

    assert "2025-12" in str(error.value)

    with bd.cursor() as cur:
        cur.execute("SELECT disponible_mw FROM red.capacidad WHERE periodo = '2025-12'")
        assert float(cur.fetchone()[0]) == 40.0


@pytest.mark.db
def test_reescribir_es_posible_si_se_pide_a_conciencia(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])
    guardar_capacidad(bd, [_cap("2025-12", 55.0)], rehacer=True)

    with bd.cursor() as cur:
        cur.execute("SELECT disponible_mw FROM red.capacidad WHERE periodo = '2025-12'")
        assert float(cur.fetchone()[0]) == 55.0
