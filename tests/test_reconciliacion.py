import pytest

from grid_core.dominio import Subestacion
from grid_core.ingesta.reconciliacion import reconciliar
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_subestaciones


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_VIEJO", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULCE"),
    ])
    return conn


@pytest.mark.db
def test_reusa_el_identificador_que_ya_existe(bd):
    entrantes = [Subestacion(id="R1299_58038225", distribuidora="R1-299",
                             codigo="58038225", nombre="AGUADULC")]

    resultado = reconciliar(bd, entrantes)

    assert resultado.subestaciones[0].id == "R1299_VIEJO"
    assert resultado.emparejadas == 1
    assert resultado.nuevas == 0


@pytest.mark.db
def test_las_que_no_existen_entran_como_nuevas(bd):
    entrantes = [Subestacion(id="R1299_99999", distribuidora="R1-299",
                             codigo="99999", nombre="NUEVA")]

    resultado = reconciliar(bd, entrantes)

    assert resultado.subestaciones[0].id == "R1299_99999"
    assert resultado.nuevas == 1


@pytest.mark.db
def test_no_empareja_entre_distribuidoras_distintas(bd):
    entrantes = [Subestacion(id="R1002_58038225", distribuidora="R1-002",
                             codigo="58038225", nombre="OTRA")]

    resultado = reconciliar(bd, entrantes)

    assert resultado.subestaciones[0].id == "R1002_58038225"
    assert resultado.nuevas == 1


@pytest.mark.db
def test_reetiqueta_tambien_las_capacidades(bd):
    from grid_core.dominio import Capacidad

    entrantes = [Subestacion(id="R1299_58038225", distribuidora="R1-299",
                             codigo="58038225", nombre="AGUADULC")]
    caps = [Capacidad(entidad_id="R1299_58038225", entidad_tipo="rdd",
                      periodo="2026-08", servicio="gen", disponible_mw=5.0)]

    resultado = reconciliar(bd, entrantes, caps)

    assert resultado.capacidades[0].entidad_id == "R1299_VIEJO"
