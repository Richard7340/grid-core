import os

import psycopg
import pytest

from grid_core.db import conectar

# Vacía las tablas de red si el esquema ya existe. El DO $$ evita fallar en la
# primerísima ejecución, cuando todavía no se ha aplicado el esquema.
SQL_LIMPIAR = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'red' AND table_name = 'subestacion') THEN
        TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga,
                 red.zona_rdt, red.nudo_zona CASCADE;
    END IF;
END $$;
"""


BASE_DE_TRABAJO = "postgresql://gridcore:gridcore@localhost:5434/gridcore"
BASE_DE_PRUEBAS = "postgresql://gridcore:gridcore@localhost:5434/gridcore_test"


def _asegurar_base_de_pruebas() -> None:
    """Crea `gridcore_test` si no existe, con PostGIS dentro."""
    with psycopg.connect(BASE_DE_TRABAJO, autocommit=True) as admin:
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = 'gridcore_test'")
            if cur.fetchone() is None:
                cur.execute("CREATE DATABASE gridcore_test")
    with psycopg.connect(BASE_DE_PRUEBAS, autocommit=True) as c:
        with c.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS postgis")


@pytest.fixture(scope="session", autouse=True)
def base_de_pruebas():
    """Los tests NUNCA tocan la base de trabajo.

    Se aprendió por las malas: la suite vaciaba `gridcore`, donde vive el master real
    ya migrado, así que ejecutar los tests destruía el trabajo. Ahora corren contra
    `gridcore_test`, que se crea sola. Se puede forzar otra con la variable GRID_DSN.
    """
    if not os.environ.get("GRID_DSN"):
        _asegurar_base_de_pruebas()
        os.environ["GRID_DSN"] = BASE_DE_PRUEBAS
    yield


@pytest.fixture
def auditoria(monkeypatch):
    """Apunta TODO el sistema a la base viva mientras dure este test.

    Hace falta para las comprobaciones que preguntan por los datos reales —cuántos nudos
    hay cerca de un punto, contra cuántas capas se ha cruzado— cuando quien las responde
    abre su propia conexión por dentro y no acepta que se la pasen. Sin esto irían a la
    base de pruebas, que está vacía, y contestarían «cero» en verde sin haber mirado nada.

    Pedirlo por el nombre es justo lo que se busca: en la firma del test se ve que va a
    producción. Antes eso pasaba por omisión y no se veía en ninguna parte.
    """
    monkeypatch.setenv("GRID_DSN", BASE_DE_TRABAJO)
    yield BASE_DE_TRABAJO


@pytest.fixture
def conn(base_de_pruebas):
    """Conexión con la base de pruebas en limpio.

    Cada test arranca sin datos de los anteriores. Sin esto, la suite depende del
    orden alfabético de los ficheros: `test_cli.py` ejercita el flujo real de usuario
    y deja filas, lo que rompía `test_esquema_es_idempotente`. Aislar aquí resuelve
    la clase entera del problema en vez de parchear el test que la sufre.
    """
    dsn = os.environ.get("GRID_DSN", BASE_DE_PRUEBAS)
    with conectar(dsn) as c:
        with c.cursor() as cur:
            cur.execute(SQL_LIMPIAR)
        c.commit()
        yield c


# La segunda instalación, para los tests de consolidación. grid-core vive duplicado en el
# Mac y en la torre, y fundir las dos copias solo se puede probar teniendo dos bases: la
# comparación es entre dos esquemas y dos históricos, no dentro de uno.
BASE_ORIGEN = "postgresql://gridcore:gridcore@localhost:5434/gridcore_test_origen"

SQL_LIMPIAR_ORIGEN = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'red' AND table_name = 'capacidad') THEN
        TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga,
                 red.zona_rdt, red.nudo_zona CASCADE;
    END IF;
END $$;
"""


@pytest.fixture
def origen(base_de_pruebas):
    """La instalación de la que se copia. Es OTRA base de pruebas, nunca la de trabajo:
    la fusión se ensaya entre dos copias desechables y la viva la toca una persona."""
    from grid_core.migraciones import aplicar_esquema

    with psycopg.connect(BASE_DE_PRUEBAS, autocommit=True) as admin, admin.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = 'gridcore_test_origen'")
        if cur.fetchone() is None:
            cur.execute("CREATE DATABASE gridcore_test_origen")

    with conectar(BASE_ORIGEN) as c:
        aplicar_esquema(c)
        with c.cursor() as cur:
            cur.execute(SQL_LIMPIAR_ORIGEN)
        c.commit()
        yield c


@pytest.fixture
def destino(conn):
    """La instalación que manda: la que ya tiene el histórico largo."""
    from grid_core.migraciones import aplicar_esquema

    aplicar_esquema(conn)
    return conn
