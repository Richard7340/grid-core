"""Cómo se agrega la capacidad de una subestación con varias posiciones.

Verificado sobre el fichero real de e-distribución de agosto de 2026 (1.850 filas,
711 subestaciones con varias posiciones):
  - la capacidad OCUPADA difiere entre posiciones en el 93% de los casos: es lo que
    hay conectado en cada celda concreta, así que se suma.
  - la capacidad DISPONIBLE coincide en el 89%: es un límite compartido aguas arriba
    visto desde varias posiciones, así que sumarla contaría el mismo hueco dos veces.
    Se toma el máximo, que es lo máximo que se puede pedir en esa subestación.
"""

import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_subestaciones


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_C_66", distribuidora="R1-299", codigo="C",
                    nombre="COLON", tension_kv=66),
        Subestacion(id="R1299_C_15", distribuidora="R1-299", codigo="C",
                    nombre="COLON", tension_kv=15),
    ])
    guardar_capacidad(conn, [
        Capacidad(entidad_id="R1299_C_66", entidad_tipo="rdd", periodo="2026-08",
                  servicio="gen", disponible_mw=44.44, ocupada_mw=24.86),
        Capacidad(entidad_id="R1299_C_15", entidad_tipo="rdd", periodo="2026-08",
                  servicio="gen", disponible_mw=14.90, ocupada_mw=0.0),
    ])
    return conn


@pytest.mark.db
def test_la_vista_agrupa_las_posiciones_de_una_subestacion(bd):
    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.v_capacidad_subestacion")
        assert cur.fetchone()[0] == 1


@pytest.mark.db
def test_el_hueco_libre_es_el_maximo_no_la_suma(bd):
    """Sumar daría 59,34 MW y sería mentira: son 44,44 vistos desde dos celdas."""
    with bd.cursor() as cur:
        cur.execute("SELECT disponible_mw FROM red.v_capacidad_subestacion")
        assert float(cur.fetchone()[0]) == 44.44


@pytest.mark.db
def test_de_lo_ocupado_se_publican_las_dos_lecturas(bd):
    """El anexo de UFD dice que la ocupada incluye lo de aguas abajo, lo que implicaría
    no sumarla. Pero el dato real no respalda esa regla (solo la cumplen el 47% de las
    subestaciones de UFD), así que no se elige: se publican ambas y se declara la duda."""
    with bd.cursor() as cur:
        cur.execute("SELECT ocupada_suma_mw, ocupada_max_mw FROM red.v_capacidad_subestacion")
        suma, maximo = cur.fetchone()

    assert float(suma) == 24.86
    assert float(maximo) == 24.86


@pytest.mark.db
def test_conserva_de_donde_viene(bd):
    with bd.cursor() as cur:
        cur.execute(
            "SELECT nombre, distribuidora, periodo, servicio, posiciones "
            "FROM red.v_capacidad_subestacion"
        )
        nombre, distribuidora, periodo, servicio, posiciones = cur.fetchone()

    assert nombre == "COLON"
    assert distribuidora == "R1-299"
    assert periodo == "2026-08"
    assert servicio == "gen"
    assert posiciones == 2


@pytest.mark.db
def test_publica_tambien_la_cota_optimista_para_no_ocultarla(bd):
    """No elegimos por el usuario: se dan las dos cifras y se explica cuál es cuál."""
    with bd.cursor() as cur:
        cur.execute("SELECT disponible_mw, disponible_suma_mw FROM red.v_capacidad_subestacion")
        maximo, suma = cur.fetchone()

    assert float(maximo) == 44.44          # cota inferior, conservadora
    assert round(float(suma), 2) == 59.34  # cota superior, optimista


@pytest.mark.db
def test_la_lectura_intermedia_deduplica_los_valores_repetidos(bd):
    """COLON publica números distintos en sus dos posiciones, así que se cuentan las dos."""
    with bd.cursor() as cur:
        cur.execute("SELECT disponible_dedup_mw FROM red.v_capacidad_subestacion")
        assert round(float(cur.fetchone()[0]), 2) == 59.34
