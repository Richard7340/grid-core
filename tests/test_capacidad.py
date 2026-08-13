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


@pytest.mark.db
def test_dos_fuentes_distintas_pueden_cargar_el_mismo_mes(bd):
    """El histórico se protege por SUBESTACIÓN, no por mes.

    Cuando e-distribución y UFD publican agosto, son subestaciones distintas: no hay
    colisión real. Bloquear por periodo suelto obligaría a desactivar la protección
    en la ingesta normal, que es justo donde más falta hace.
    """
    guardar_subestaciones(bd, [
        Subestacion(id="DE_EDIST", distribuidora="R1-299", nombre="A"),
        Subestacion(id="DE_UFD", distribuidora="R1-002", nombre="B"),
    ])

    guardar_capacidad(bd, [Capacidad(entidad_id="DE_EDIST", entidad_tipo="rdd",
                                     periodo="2026-08", servicio="gen", disponible_mw=1.0)])
    guardar_capacidad(bd, [Capacidad(entidad_id="DE_UFD", entidad_tipo="rdd",
                                     periodo="2026-08", servicio="gen", disponible_mw=2.0)])

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad WHERE periodo = '2026-08'")
        assert cur.fetchone()[0] == 2


@pytest.mark.db
def test_la_misma_subestacion_sigue_protegida(bd):
    """Pero recargar LA MISMA subestación en el mismo mes sigue estando prohibido."""
    guardar_capacidad(bd, [_cap("2026-08", 40.0)])

    with pytest.raises(PeriodoYaCargado):
        guardar_capacidad(bd, [_cap("2026-08", 999.0)])


@pytest.mark.db
def test_generacion_y_demanda_del_mismo_mes_conviven(bd):
    """Y generación y demanda son servicios distintos de la misma subestación."""
    guardar_capacidad(bd, [Capacidad(entidad_id="S1", entidad_tipo="rdd",
                                     periodo="2026-08", servicio="gen", disponible_mw=1.0)])
    guardar_capacidad(bd, [Capacidad(entidad_id="S1", entidad_tipo="rdd",
                                     periodo="2026-08", servicio="dem", disponible_mw=2.0)])

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad WHERE periodo = '2026-08'")
        assert cur.fetchone()[0] == 2
