"""Conexión a PostGIS."""

from contextlib import contextmanager

import psycopg

DSN_POR_DEFECTO = "postgresql://gridcore:gridcore@localhost:5434/gridcore"


@contextmanager
def conectar(dsn: str = DSN_POR_DEFECTO):
    """Abre una conexión y la cierra al salir."""
    conn = psycopg.connect(dsn)
    try:
        yield conn
    finally:
        conn.close()
