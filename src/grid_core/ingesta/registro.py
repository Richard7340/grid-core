"""Auditoría de cada carga: de dónde vino el dato y con qué incidencias entró."""

import json


def anotar_carga(
    conn,
    fuente: str,
    periodo: str,
    fichero: str,
    sha256: str,
    filas: int,
    estado: str,
    incidencias: list[str] | None = None,
) -> int:
    """Registra la carga y devuelve su id. Repetir el mismo fichero devuelve el id existente."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO red.carga (fuente, periodo, fichero, sha256, filas, estado, incidencias)
            VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (fuente, periodo, sha256) DO UPDATE SET estado = EXCLUDED.estado
            RETURNING id
            """,
            (fuente, periodo, fichero, sha256, filas, estado, json.dumps(incidencias or [])),
        )
        carga_id = cur.fetchone()[0]
    conn.commit()
    return carga_id


def ultima_carga(conn, fuente: str) -> dict | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT periodo, fichero, filas, estado, incidencias FROM red.carga "
            "WHERE fuente = %s ORDER BY periodo DESC, cargado_en DESC LIMIT 1",
            (fuente,),
        )
        fila = cur.fetchone()

    if fila is None:
        return None
    return {
        "periodo": fila[0],
        "fichero": fila[1],
        "filas": fila[2],
        "estado": fila[3],
        "incidencias": fila[4],
    }
