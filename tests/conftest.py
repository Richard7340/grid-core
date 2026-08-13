import os

import pytest

from grid_core.db import conectar

# Vacía las tablas de red si el esquema ya existe. El DO $$ evita fallar en la
# primerísima ejecución, cuando todavía no se ha aplicado el esquema.
SQL_LIMPIAR = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'red' AND table_name = 'subestacion') THEN
        TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE;
    END IF;
END $$;
"""


@pytest.fixture
def conn():
    """Conexión a PostGIS con la base en limpio.

    Cada test arranca sin datos de los anteriores. Sin esto, la suite depende del
    orden alfabético de los ficheros: `test_cli.py` ejercita el flujo real de usuario
    y deja filas, lo que rompía `test_esquema_es_idempotente`. Aislar aquí resuelve
    la clase entera del problema en vez de parchear el test que la sufre.
    """
    dsn = os.environ.get(
        "GRID_DSN",
        "postgresql://gridcore:gridcore@localhost:5434/gridcore",
    )
    with conectar(dsn) as c:
        with c.cursor() as cur:
            cur.execute(SQL_LIMPIAR)
        c.commit()
        yield c
