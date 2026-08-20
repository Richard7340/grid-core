import os

import psycopg
import pytest

from grid_core.db import conectar

# Lo que se vacía antes de cada test. Durante mucho tiempo fueron solo las tablas de `red`,
# y eso convertía a `capas` y `catastro` en memoria compartida entre tests: lo que uno
# escribía allí decidía el resultado del siguiente. Se vio construyendo el conector, un
# test dejó una capa cargada y el de al lado, que comprueba justo el caso «no hay capas»,
# empezó a fallar sin que nadie hubiera tocado su código. El orden de los ficheros no puede
# ser parte de la lógica de una suite.
TABLAS_QUE_SE_VACIAN = (
    "red.capacidad", "red.subestacion", "red.nudo_rdt", "red.carga",
    "red.zona_rdt", "red.nudo_zona",
    "capas.geometria", "capas.troceada", "capas.capa_vectorial", "capas.capa",
    "capas.servicio",
    "catastro.edificio",
)


def _tablas_existentes(conn) -> list[str]:
    """Las de la lista que ya están creadas. En la primerísima ejecución no hay ninguna."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_schema || '.' || table_name FROM information_schema.tables "
            "WHERE table_type = 'BASE TABLE'"
        )
        hay = {fila[0] for fila in cur.fetchall()}
    return [t for t in TABLAS_QUE_SE_VACIAN if t in hay]


def vaciar(conn) -> None:
    """Deja la base en limpio, y se niega en redondo si no es una base de pruebas.

    La salvaguarda no sobra. Hoy ningún test pide a la vez `conn` y `auditoria`, que es la
    que mueve la conexión a producción, así que este truncado no puede alcanzarla. Pero es
    UNA LÍNEA de distancia, y al otro lado hay un millón de edificios que tardaron días en
    cargarse. Desde que aquí se vacía también `catastro`, el precio de ese descuido dejó de
    ser recuperable, así que la garantía deja de depender de que nadie se equivoque.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT current_database()")
        base = cur.fetchone()[0]

    if "test" not in base:
        raise RuntimeError(
            f"Vaciar '{base}' no: esto solo corre contra una base de pruebas, y su nombre "
            f"tiene que decirlo. Si de verdad hace falta mirar la base de trabajo, se usa "
            f"el fixture `auditoria`, que es de solo lectura por convención."
        )

    tablas = _tablas_existentes(conn)
    if tablas:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE " + ", ".join(tablas) + " CASCADE")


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
        vaciar(c)
        c.commit()
        yield c


# La segunda instalación, para los tests de consolidación. grid-core vive duplicado en el
# Mac y en la torre, y fundir las dos copias solo se puede probar teniendo dos bases: la
# comparación es entre dos esquemas y dos históricos, no dentro de uno.
BASE_ORIGEN = "postgresql://gridcore:gridcore@localhost:5434/gridcore_test_origen"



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
        vaciar(c)
        c.commit()
        yield c


@pytest.fixture
def destino(conn):
    """La instalación que manda: la que ya tiene el histórico largo."""
    from grid_core.migraciones import aplicar_esquema

    aplicar_esquema(conn)
    return conn
