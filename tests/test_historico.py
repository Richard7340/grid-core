import pytest

from grid_core.comandos.ingerir import periodos_pendientes
from grid_core.ingesta.registro import anotar_carga
from grid_core.migraciones import aplicar_esquema


@pytest.mark.db
def test_propone_todos_los_periodos_si_no_hay_nada_cargado(conn):
    aplicar_esquema(conn)
    publicados = {"2026-06": "u1", "2026-07": "u2", "2026-08": "u3"}

    assert periodos_pendientes(conn, "R1-299", publicados, "gen") == ["2026-06", "2026-07", "2026-08"]


@pytest.mark.db
def test_omite_los_periodos_que_ya_estan_cargados(conn):
    aplicar_esquema(conn)
    anotar_carga(conn, fuente="R1-299", periodo="2026-06", servicio="gen",
                 fichero="a.csv", sha256="a", filas=10, estado="ok")
    publicados = {"2026-06": "u1", "2026-07": "u2"}

    assert periodos_pendientes(conn, "R1-299", publicados, "gen") == ["2026-07"]


@pytest.mark.db
def test_los_devuelve_en_orden_cronologico(conn):
    aplicar_esquema(conn)
    publicados = {"2026-08": "c", "2025-09": "a", "2026-01": "b"}

    assert periodos_pendientes(conn, "R1-002", publicados, "gen") == ["2025-09", "2026-01", "2026-08"]


@pytest.mark.db
def test_los_pendientes_se_calculan_por_servicio(conn):
    """Cargar la generación de un mes no debe hacer creer que su demanda ya está."""
    aplicar_esquema(conn)
    anotar_carga(conn, fuente="R1-299", periodo="2026-08", servicio="gen",
                 fichero="g.csv", sha256="g", filas=10, estado="ok")
    publicados = {"2026-08": "url"}

    assert periodos_pendientes(conn, "R1-299", publicados, "gen") == []
    assert periodos_pendientes(conn, "R1-299", publicados, "dem") == ["2026-08"]
