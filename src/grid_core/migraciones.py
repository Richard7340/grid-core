"""Aplicación del esquema de base de datos."""

from pathlib import Path

RUTA_ESQUEMA = Path(__file__).parent / "esquema.sql"


def aplicar_esquema(conn) -> None:
    """Aplica el esquema. Es idempotente: se puede llamar tantas veces como haga falta."""
    sql = RUTA_ESQUEMA.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
