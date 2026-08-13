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
    servicio: str = "desconocido",
    incidencias: list[str] | None = None,
) -> int:
    """Registra la carga y devuelve su id. Repetir el mismo fichero devuelve el id existente."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO red.carga
                (fuente, periodo, servicio, fichero, sha256, filas, estado, incidencias)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (fuente, periodo, servicio, sha256)
                DO UPDATE SET estado = EXCLUDED.estado
            RETURNING id
            """,
            (fuente, periodo, servicio, fichero, sha256, filas, estado, json.dumps(incidencias or [])),
        )
        carga_id = cur.fetchone()[0]
    conn.commit()
    return carga_id


def ultima_carga(conn, fuente: str, servicio: str | None = None) -> dict | None:
    """La última carga de una fuente. Si se indica el servicio, la última DE ESE servicio:
    generación y demanda tienen recuentos distintos y compararlos entre sí da falsas alarmas."""
    condicion = "WHERE fuente = %s" + (" AND servicio = %s" if servicio else "")
    parametros = (fuente, servicio) if servicio else (fuente,)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT periodo, fichero, filas, estado, incidencias FROM red.carga "
            + condicion
            + " ORDER BY periodo DESC, cargado_en DESC LIMIT 1",
            parametros,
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
