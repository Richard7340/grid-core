"""Conexión a PostGIS.

Hay dos bases y la diferencia importa: `gridcore` es la de trabajo, donde vive el master
migrado y los cerca de un millón de edificios que tardan días en cargarse, y `gridcore_test`
es la de pruebas, que se puede vaciar sin consecuencias.

Por omisión se va a donde diga `GRID_DSN`, y solo si nadie lo dice se va a la de trabajo.
Ese orden no es un detalle: la suite fija esa variable, así que un test que llame a
`conectar()` sin pensar acaba en la base de pruebas, que es lo correcto. Antes ocurría al
revés y varios ficheros llevaban tiempo aplicando esquemas y volcando datos sobre la base
viva sin que nadie lo notara.

Cuando un test SÍ quiere mirar la base real —comprobar que no quedan edificios sin cruzar,
o que ningún cálculo está desfasado— existe `conectar_a_la_viva()`. Auditar producción es
legítimo; hacerlo por descuido, no. La diferencia tiene que verse en el código.
"""

import os
from contextlib import contextmanager

import psycopg

DSN_POR_DEFECTO = "postgresql://gridcore:gridcore@localhost:5434/gridcore"


def dsn_actual() -> str:
    """La base a la que se va si nadie dice otra cosa."""
    return os.environ.get("GRID_DSN") or DSN_POR_DEFECTO


@contextmanager
def conectar(dsn: str | None = None):
    """Abre una conexión y la cierra al salir.

    Sin argumento respeta `GRID_DSN`, que es como la suite se mantiene lejos de la base de
    trabajo. Pasar el DSN a mano sigue funcionando para quien necesite una base concreta.
    """
    conn = psycopg.connect(dsn or dsn_actual())
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def conectar_a_la_viva():
    """La base de trabajo, ignorando `GRID_DSN`.

    Es para las auditorías: preguntas que solo tienen sentido contra los datos reales, como
    si queda algún edificio sin cruzar con las capas. Contra una base vacía esas preguntas
    se responderían solas en verde, y un test que pasa sin comprobar nada es peor que no
    tener el test, porque además tranquiliza.
    """
    conn = psycopg.connect(DSN_POR_DEFECTO)
    try:
        yield conn
    finally:
        conn.close()
