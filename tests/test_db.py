import pytest


@pytest.mark.db
def test_postgis_disponible(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT PostGIS_Version()")
        version = cur.fetchone()[0]

    assert version.startswith("3.")
