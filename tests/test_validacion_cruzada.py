import pytest

from grid_core.analisis.validacion_cruzada import contrastar, datar_cnmc
from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_subestaciones


def _fila_cnmc(subestacion: str, tension: float, disponible: float) -> dict:
    return {
        "GESTOR_RED": "R1-299",
        "SUBESTACION": subestacion,
        "NIVEL_TENSION": tension,
        "CAP_DISPONIBLE": disponible,
    }


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_58038225_66", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULC", tension_kv=66),
        Subestacion(id="R1299_99999_20", distribuidora="R1-299", codigo="99999",
                    nombre="ALBOX", tension_kv=20),
    ])
    guardar_capacidad(conn, [
        Capacidad(entidad_id="R1299_58038225_66", entidad_tipo="rdd", periodo="2026-07",
                  servicio="gen", disponible_mw=5.0),
        Capacidad(entidad_id="R1299_99999_20", entidad_tipo="rdd", periodo="2026-07",
                  servicio="gen", disponible_mw=10.0),
        Capacidad(entidad_id="R1299_58038225_66", entidad_tipo="rdd", periodo="2026-06",
                  servicio="gen", disponible_mw=99.0),
        Capacidad(entidad_id="R1299_99999_20", entidad_tipo="rdd", periodo="2026-06",
                  servicio="gen", disponible_mw=99.0),
    ])
    return conn


@pytest.mark.db
def test_acuerdo_total_cuando_todos_los_valores_coinciden(bd):
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("ALBOX", 20, 10.0)]

    resultado = contrastar(bd, filas, "R1-299", "2026-07")

    assert resultado.comparados == 2
    assert resultado.coinciden == 2
    assert resultado.discrepan == 0
    assert resultado.acuerdo == 100.0


@pytest.mark.db
def test_acuerdo_parcial_cuando_algun_valor_no_cuadra(bd):
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("ALBOX", 20, 999.0)]

    resultado = contrastar(bd, filas, "R1-299", "2026-07")

    assert resultado.comparados == 2
    assert resultado.coinciden == 1
    assert resultado.discrepan == 1
    assert resultado.acuerdo == 50.0


@pytest.mark.db
def test_cuenta_lo_que_solo_esta_en_uno_de_los_dos(bd):
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("NUEVA", 132, 1.0)]

    resultado = contrastar(bd, filas, "R1-299", "2026-07")

    assert resultado.solo_cnmc == 1
    assert resultado.solo_nuestro == 1  # ALBOX no está en las filas de la CNMC


@pytest.mark.db
def test_datar_encuentra_el_periodo_con_mayor_acuerdo(bd):
    """Los valores de la muestra son los de julio: en junio todo vale 99 y no cuadra."""
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("ALBOX", 20, 10.0)]

    periodo, acuerdo = datar_cnmc(bd, filas, "R1-299")

    assert periodo == "2026-07"
    assert acuerdo == 100.0


@pytest.mark.db
def test_datar_devuelve_none_si_no_hay_nada_con_que_comparar(conn):
    aplicar_esquema(conn)

    periodo, acuerdo = datar_cnmc(conn, [_fila_cnmc("NADIE", 66, 5.0)], "R1-299")

    assert periodo is None
    assert acuerdo == 0.0
