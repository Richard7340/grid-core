import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.ingesta.reconciliacion import reconciliar_por_nombre
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_subestaciones


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_58038225_66", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULC", tension_kv=66),
    ])
    return conn


@pytest.mark.db
def test_empareja_por_nombre_cuando_el_codigo_de_la_entrante_no_coincide(bd):
    """La CNMC trae 'AGUADULC' como codigo (porque es lo que trae en subestacion), y
    aunque no coincide con el código real de la base, el nombre y la tensión sí."""
    entrante = Subestacion(id="R1299_AGUADULC_66", distribuidora="R1-299",
                           codigo="AGUADULC", nombre="AGUADULC", tension_kv=66)

    resultado = reconciliar_por_nombre(bd, [entrante])

    assert resultado.subestaciones[0].id == "R1299_58038225_66"
    assert resultado.emparejadas == 1
    assert resultado.nuevas == 0


@pytest.mark.db
def test_no_toca_un_id_que_ya_existe_tal_cual(bd):
    entrante = Subestacion(id="R1299_58038225_66", distribuidora="R1-299",
                           codigo="58038225", nombre="AGUADULC", tension_kv=66)

    resultado = reconciliar_por_nombre(bd, [entrante])

    assert resultado.subestaciones[0].id == "R1299_58038225_66"
    assert resultado.emparejadas == 1


@pytest.mark.db
def test_respeta_la_tension_el_mismo_nombre_a_dos_tensiones_son_distintas(bd):
    """AGUADULC a 20 kV no existe en la base (solo la de 66): tiene que entrar como nueva,
    no confundirse con la de 66 kV."""
    entrante = Subestacion(id="R1299_AGUADULC_20", distribuidora="R1-299",
                           codigo="AGUADULC", nombre="AGUADULC", tension_kv=20)

    resultado = reconciliar_por_nombre(bd, [entrante])

    assert resultado.subestaciones[0].id == "R1299_AGUADULC_20"
    assert resultado.nuevas == 1
    assert resultado.emparejadas == 0


@pytest.mark.db
def test_no_cruza_distribuidoras_distintas(bd):
    entrante = Subestacion(id="R1002_AGUADULC_66", distribuidora="R1-002",
                           codigo="AGUADULC", nombre="AGUADULC", tension_kv=66)

    resultado = reconciliar_por_nombre(bd, [entrante])

    assert resultado.subestaciones[0].id == "R1002_AGUADULC_66"
    assert resultado.nuevas == 1


@pytest.mark.db
def test_no_adivina_si_hay_varios_candidatos_con_el_mismo_nombre_y_tension(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_X_66_1", distribuidora="R1-299", codigo="X1",
                    nombre="EIRIS", tension_kv=66),
        Subestacion(id="R1299_X_66_2", distribuidora="R1-299", codigo="X2",
                    nombre="EIRIS", tension_kv=66),
    ])
    entrante = Subestacion(id="R1299_EIRIS_66", distribuidora="R1-299",
                           codigo="EIRIS", nombre="EIRIS", tension_kv=66)

    resultado = reconciliar_por_nombre(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1299_EIRIS_66"
    assert resultado.ambiguas == 1
    assert resultado.emparejadas == 0


@pytest.mark.db
def test_ignora_espacios_extra_y_mayusculas_al_comparar_nombres(bd):
    entrante = Subestacion(id="R1299_AGUADULC_66", distribuidora="R1-299",
                           codigo="AGUADULC", nombre="  aguadulc  ", tension_kv=66)

    resultado = reconciliar_por_nombre(bd, [entrante])

    assert resultado.subestaciones[0].id == "R1299_58038225_66"
    assert resultado.emparejadas == 1


@pytest.mark.db
def test_reetiqueta_tambien_las_capacidades(bd):
    entrante = Subestacion(id="R1299_AGUADULC_66", distribuidora="R1-299",
                           codigo="AGUADULC", nombre="AGUADULC", tension_kv=66)
    caps = [Capacidad(entidad_id="R1299_AGUADULC_66", entidad_tipo="rdd",
                      periodo="2026-07", servicio="gen", disponible_mw=3.0)]

    resultado = reconciliar_por_nombre(bd, [entrante], caps)

    assert resultado.capacidades[0].entidad_id == "R1299_58038225_66"
