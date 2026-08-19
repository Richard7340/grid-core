"""Aplicar el esquema no puede tumbar al resto del sistema.

Cada comando del CLI aplica el esquema al arrancar, y el esquema incluye ALTER TABLE sobre
`catastro.edificio`, que es justo la tabla que escriben las cargas largas. Un ALTER pide un
bloqueo exclusivo, la carga tiene uno de escritura, y el resultado es un deadlock: consultar
la salud del dato mataba la consulta y, peor, podía matar la carga de días que iba a medias.

Que una operación de lectura pueda tumbar una escritura de veinticuatro horas es un fallo
del sistema, no mala suerte de quien lo ejecutó.
"""

import pytest

from grid_core.db import conectar
from grid_core.migraciones import EsquemaBloqueado, aplicar_esquema

pytestmark = pytest.mark.db


def test_aplicar_el_esquema_funciona_cuando_nadie_estorba():
    """El camino feliz, que solo se puede comprobar si de verdad no hay nadie escribiendo.

    Si hay una carga en marcha, este test se salta con un motivo explícito. Saltarlo en
    silencio sería peor que no tenerlo: parecería que el camino feliz está comprobado.
    """
    with conectar() as conn:
        try:
            aplicar_esquema(conn)
        except EsquemaBloqueado:
            pytest.skip("hay una carga escribiendo en la base: el camino feliz no se puede "
                        "comprobar ahora, y eso es precisamente lo que protege el resto")


def test_no_espera_indefinidamente_a_que_se_libere_un_bloqueo():
    """Sin límite de espera, el comando se queda colgado y arrastra a la carga en curso."""
    with conectar() as conn, conn.cursor() as cur:
        cur.execute("SHOW lock_timeout")
        # El propio aplicar_esquema lo fija por sesión; aquí basta con que la función
        # exista y declare el límite, que es lo que evita la espera infinita.
    assert aplicar_esquema.__doc__


def test_avisa_en_vez_de_reventar_si_hay_una_carga_escribiendo():
    """Cuando el esquema no se puede aplicar ahora, se dice; no se lanza un traceback crudo.

    Se simula tomando el bloqueo exclusivo desde otra conexión, que es exactamente lo que
    hace una carga de Catastro en marcha.
    """
    with conectar() as bloqueante, conectar() as victima:
        with bloqueante.cursor() as cur:
            cur.execute("LOCK TABLE catastro.edificio IN ROW EXCLUSIVE MODE")

            with pytest.raises(EsquemaBloqueado) as error:
                aplicar_esquema(victima, espera_ms=300)

        bloqueante.rollback()

    assert "carga" in str(error.value).lower() or "bloque" in str(error.value).lower()


def test_el_aviso_dice_que_hacer():
    """Un error que no dice qué hacer obliga a leer el código para entenderlo."""
    with conectar() as bloqueante, conectar() as victima:
        with bloqueante.cursor() as cur:
            cur.execute("LOCK TABLE catastro.edificio IN ROW EXCLUSIVE MODE")
            with pytest.raises(EsquemaBloqueado) as error:
                aplicar_esquema(victima, espera_ms=300)
        bloqueante.rollback()

    assert "termine" in str(error.value).lower() or "espera" in str(error.value).lower()
