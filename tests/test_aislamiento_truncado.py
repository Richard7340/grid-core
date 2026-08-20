"""Que el arranque en limpio de cada test alcance a TODAS las tablas, y solo a las de pruebas.

Dos fallos distintos, y el segundo es mucho peor que el primero.

El que se sufrió: el fixture `conn` vaciaba las tablas de `red` y nada más, así que lo que
un test escribiera en `capas` o en `catastro` sobrevivía al siguiente y decidía su
resultado. Se vio en el conector: un test dejó una capa cargada y el de al lado, que
comprueba justo el caso «no hay capas», empezó a fallar sin que nadie tocara su código.

El que NO se ha sufrido y por eso hay que blindar antes: ese mismo truncado, apuntando a la
base de trabajo. Hoy es imposible porque ningún test pide a la vez `conn` y `auditoria`,
que es la que mueve la conexión a producción. Pero es una línea de distancia, y del otro
lado hay un millón de edificios que tardaron días en cargarse.
"""

import psycopg
import pytest

from conftest import BASE_DE_TRABAJO, TABLAS_QUE_SE_VACIAN, vaciar

pytestmark = pytest.mark.db


def test_el_truncado_se_niega_a_correr_contra_la_base_de_trabajo():
    """La salvaguarda que faltaba. No se confía en que nadie mezcle los fixtures: se
    comprueba contra qué base se está a punto de escribir, y si no es de pruebas se para."""
    with psycopg.connect(BASE_DE_TRABAJO) as viva:
        with pytest.raises(RuntimeError, match="pruebas"):
            vaciar(viva)


def test_lo_que_escribe_un_test_no_llega_al_siguiente(conn):
    """La otra mitad: este deja basura a propósito y el de arriba comprueba que no queda.
    Juntos cierran el ciclo, que un solo test no puede demostrar por su cuenta."""
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, "
            "protocolo) VALUES ('basura', 'x', 'nacional', 'x', 'x', 'x', 'x')"
        )
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM capas.servicio")
        assert cur.fetchone()[0] == 1


def test_cada_test_arranca_con_capas_y_catastro_vacios(conn):
    """No solo `red`. Si esto falla, el test de al lado depende de este."""
    with conn.cursor() as cur:
        for tabla in TABLAS_QUE_SE_VACIAN:
            cur.execute(f"SELECT count(*) FROM {tabla}")
            assert cur.fetchone()[0] == 0, f"{tabla} llega con datos del test anterior"
