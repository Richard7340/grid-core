"""Aplicación del esquema de base de datos.

Cada comando del CLI aplica el esquema al arrancar, y el esquema incluye ALTER TABLE sobre
`catastro.edificio`, que es la tabla que escriben las cargas largas. Un ALTER necesita un
bloqueo exclusivo y una carga en marcha tiene uno de escritura: sin límite de espera eso es
un deadlock, y PostgreSQL lo resuelve matando a uno de los dos. Puede tocarle a la carga de
veinticuatro horas que iba por la mitad.

Que preguntar por la salud del dato pueda tumbar una carga de días es un fallo de diseño,
no mala suerte. Así que aquí se espera un tiempo corto y, si no se puede, se dice qué pasa
y qué hacer, en vez de dejar un traceback de bloqueo que no explica nada a quien lo lee.
"""

from pathlib import Path

RUTA_ESQUEMA = Path(__file__).parent / "esquema.sql"

# Lo justo para colarse entre dos escrituras de una carga en curso, y lo bastante corto
# para no quedarse esperando ni arriesgar un deadlock.
ESPERA_POR_DEFECTO_MS = 3000


class EsquemaBloqueado(RuntimeError):
    """No se pudo aplicar el esquema porque algo está escribiendo en las tablas."""


def aplicar_esquema(conn, espera_ms: int = ESPERA_POR_DEFECTO_MS) -> None:
    """Aplica el esquema. Es idempotente: se puede llamar tantas veces como haga falta.

    `espera_ms` acota cuánto se espera por un bloqueo. Superado ese tiempo se levanta
    `EsquemaBloqueado` en vez de seguir esperando, porque lo segundo acaba en deadlock y
    el deadlock puede llevarse por delante una carga larga.
    """
    sql = RUTA_ESQUEMA.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        # El límite se fija en la sesión, no en la transacción: los ALTER van dentro del
        # mismo bloque y tienen que heredarlo todos.
        cur.execute(f"SET lock_timeout = {int(espera_ms)}")
        try:
            cur.execute(sql)
        except Exception as error:
            conn.rollback()
            nombre = type(error).__name__
            if nombre in ("LockNotAvailable", "DeadlockDetected"):
                raise EsquemaBloqueado(
                    "No se pudo aplicar el esquema: hay una carga escribiendo en la base "
                    "ahora mismo. El esquema NO se ha tocado y la carga sigue intacta. "
                    "Espera a que termine y vuelve a intentarlo."
                ) from error
            raise
    conn.commit()
