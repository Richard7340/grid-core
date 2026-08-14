import pytest

from grid_core.migraciones import aplicar_esquema


@pytest.mark.db
def test_esquema_crea_las_tablas(conn):
    aplicar_esquema(conn)

    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'red' AND table_type = 'BASE TABLE' "
            "ORDER BY table_name"
        )
        tablas = [fila[0] for fila in cur.fetchall()]

    assert tablas == [
        "capacidad", "capacidad_rdt", "carga", "margen_criterio_rdt", "nudo_rdt", "nudo_zona",
        "subestacion", "zona_rdt",
    ]


@pytest.mark.db
def test_esquema_es_idempotente(conn):
    aplicar_esquema(conn)
    aplicar_esquema(conn)

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion")
        assert cur.fetchone()[0] == 0
