from pathlib import Path

import pytest

from grid_core.comandos import ingerir as comando
from grid_core.comandos.ingerir import periodos_pendientes, recuperar_historico
from grid_core.ingesta.registro import anotar_carga
from grid_core.migraciones import aplicar_esquema

FIXTURES = Path(__file__).parent / "fixtures"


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


@pytest.mark.db
def test_tropezar_con_un_periodo_ya_cargado_no_aborta_el_resto(conn, monkeypatch):
    """Lo que pasó de verdad contra la web: el histórico moría en 2025-12.

    El master ya tenía ese mes, saltaba la protección de inmutabilidad y la excepción
    se llevaba por delante los ocho periodos siguientes, que sí faltaban.
    """
    aplicar_esquema(conn)
    contenido = (FIXTURES / "edist_2026_08_generacion.csv").read_bytes()
    publicados = {"2025-12": "url_dic", "2026-01": "url_ene", "2026-02": "url_feb"}

    monkeypatch.setattr(comando, "periodos_publicados",
                        lambda fuente, servicio: publicados if servicio == "gen" else {})
    monkeypatch.setattr(comando, "descargar", lambda url, **kwargs: contenido)

    # 2025-12 ya está en la base pero SIN registro de carga, que es como lo dejó la
    # migración del master: por eso se cuela entre los pendientes y acaba chocando.
    comando.ingerir_fichero(
        conn, fuente=comando.FUENTES["R1-299"], contenido=contenido,
        nombre_fichero="dic.csv", periodo="2025-12", servicio="gen",
    )
    with conn.cursor() as cur:
        cur.execute("UPDATE red.capacidad SET carga_id = NULL")
        cur.execute("DELETE FROM red.carga")
    conn.commit()

    resumenes = recuperar_historico(conn, "R1-299")
    por_periodo = {r.periodo: r.estado for r in resumenes}

    assert por_periodo["2025-12"] == "ya_cargado"
    assert por_periodo["2026-01"] == "ok"
    assert por_periodo["2026-02"] == "ok"
