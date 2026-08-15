"""Reconciliación en cascada: prueba varias formas de identificar la misma subestación
y se queda con la primera que dé un resultado inequívoco.

i-DE es el caso que obligó a esto: por nombre casaban 2 de 2.989, por posición 1.937 de
2.013 (ver README de la sesión). Cada test aísla un escalón de la cascada.
"""

import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.ingesta.reconciliacion import reconciliar_en_cascada
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_subestaciones


@pytest.mark.db
def test_el_id_exacto_gana_y_no_toca_nada(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_58038225_66", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULC", tension_kv=66),
    ])
    entrante = Subestacion(id="R1299_58038225_66", distribuidora="R1-299",
                           codigo="58038225", nombre="AGUADULC", tension_kv=66)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1299_58038225_66"
    assert resultado.emparejadas == 1
    assert resultado.por_metodo["id"] == 1
    assert resultado.por_metodo["codigo"] == 0


@pytest.mark.db
def test_empareja_por_codigo_cuando_el_id_no_existe(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_VIEJO", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULCE", tension_kv=66),
    ])
    entrante = Subestacion(id="R1299_58038225_66", distribuidora="R1-299",
                           codigo="58038225", nombre="AGUADULC", tension_kv=66)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1299_VIEJO"
    assert resultado.emparejadas == 1
    assert resultado.por_metodo["codigo"] == 1


@pytest.mark.db
def test_empareja_por_posicion_cuando_no_hay_codigo(conn):
    """El caso de i-DE: por nombre casaban 2 de 2.989, por posición 1.937 de 2.013."""
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_VIEJO", distribuidora="R1-001", codigo="27030316",
                    nombre="A.AG.POT    66.000", tension_kv=66,
                    lat=39.4900, lon=-0.4600),
    ])

    entrante = Subestacion(id="R1001_ST_AG_POT_66", distribuidora="R1-001",
                           codigo="ST AG POT", nombre="ST AG POT", tension_kv=66,
                           lat=39.4900, lon=-0.4600)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1001_VIEJO"
    assert resultado.por_metodo["posicion"] == 1


@pytest.mark.db
def test_empareja_por_nombre_ignorando_el_prefijo_st(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_BENIDORM", distribuidora="R1-001", codigo="12345",
                    nombre="BENIDORM", tension_kv=132),
    ])
    # Sin código y sin coordenadas: nada distinto de nombre puede decidir.
    entrante = Subestacion(id="R1001_ST_BENIDORM", distribuidora="R1-001",
                           codigo=None, nombre="ST BENIDORM", tension_kv=132)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1001_BENIDORM"
    assert resultado.por_metodo["nombre"] == 1


@pytest.mark.db
def test_el_nombre_sucio_del_master_tambien_casa(conn):
    """"ABADIANO    132.00" (como quedó en el master) ↔ "ST ABADIANO" (como lo manda
    la CNMC): la tensión pegada al nombre y el prefijo ST tienen que caer los dos."""
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_ABADIANO", distribuidora="R1-001", codigo="99999",
                    nombre="ABADIANO    132.00", tension_kv=132),
    ])
    entrante = Subestacion(id="R1001_ST_ABADIANO", distribuidora="R1-001",
                           codigo=None, nombre="ST ABADIANO", tension_kv=132)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1001_ABADIANO"
    assert resultado.por_metodo["nombre"] == 1


@pytest.mark.db
def test_no_empareja_dos_posiciones_distintas_del_mismo_nombre(conn):
    """La CNMC repite el mismo nombre y tensión varias veces: si hay dos subestaciones
    reales con ese nombre y la entrante no trae posición que decante una, no se adivina."""
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_EIRIS_1", distribuidora="R1-001", codigo="A1",
                    nombre="EIRIS", tension_kv=66, lat=42.1000, lon=-8.6000),
        Subestacion(id="R1001_EIRIS_2", distribuidora="R1-001", codigo="A2",
                    nombre="EIRIS", tension_kv=66, lat=42.2000, lon=-8.7000),
    ])
    entrante = Subestacion(id="R1001_ST_EIRIS", distribuidora="R1-001",
                           codigo=None, nombre="ST EIRIS", tension_kv=66)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1001_ST_EIRIS"
    assert resultado.ambiguas == 1
    assert resultado.emparejadas == 0


@pytest.mark.db
def test_cuenta_por_que_metodo_emparejo_cada_una(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_EXACTA", distribuidora="R1-001", codigo="E",
                    nombre="EXACTA", tension_kv=20),
        Subestacion(id="R1001_A", distribuidora="R1-001", codigo="A",
                    nombre="ALFA", tension_kv=20),
        Subestacion(id="R1001_B", distribuidora="R1-001", codigo=None,
                    nombre="BETA", tension_kv=20, lat=41.0, lon=-4.0),
        Subestacion(id="R1001_C", distribuidora="R1-001", codigo=None,
                    nombre="GAMMA", tension_kv=20),
    ])
    entrantes = [
        # ya existe tal cual
        Subestacion(id="R1001_EXACTA", distribuidora="R1-001", codigo="E",
                    nombre="EXACTA", tension_kv=20),
        # por código
        Subestacion(id="R1001_A_OTRO", distribuidora="R1-001", codigo="A",
                    nombre="ALFA CAMBIADA", tension_kv=20),
        # por posición (sin código)
        Subestacion(id="R1001_B_CNMC", distribuidora="R1-001", codigo=None,
                    nombre="ST BETA RARA", tension_kv=20, lat=41.0, lon=-4.0),
        # por nombre (sin código ni posición)
        Subestacion(id="R1001_C_CNMC", distribuidora="R1-001", codigo=None,
                    nombre="ST GAMMA", tension_kv=20),
    ]

    resultado = reconciliar_en_cascada(conn, entrantes)

    assert resultado.por_metodo == {
        "id": 1, "codigo": 1, "grupo": 0, "posicion": 1, "nombre": 1,
    }
    assert resultado.emparejadas == 4


@pytest.mark.db
def test_lo_ambiguo_conserva_su_id_y_se_cuenta(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_X_1", distribuidora="R1-001", codigo="X1",
                    nombre="DUPLICADA", tension_kv=66),
        Subestacion(id="R1001_X_2", distribuidora="R1-001", codigo="X2",
                    nombre="DUPLICADA", tension_kv=66),
    ])
    entrante = Subestacion(id="R1001_DUPLICADA_NUEVA", distribuidora="R1-001",
                           codigo=None, nombre="ST DUPLICADA", tension_kv=66)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1001_DUPLICADA_NUEVA"
    assert resultado.ambiguas == 1
    assert resultado.nuevas == 0


@pytest.mark.db
def test_reetiqueta_las_capacidades_al_emparejar(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_VIEJO", distribuidora="R1-001", codigo="27030316",
                    nombre="AG POT", tension_kv=66, lat=39.49, lon=-0.46),
    ])
    entrante = Subestacion(id="R1001_ST_AG_POT", distribuidora="R1-001",
                           codigo=None, nombre="ST AG POT", tension_kv=66,
                           lat=39.49, lon=-0.46)
    caps = [Capacidad(entidad_id="R1001_ST_AG_POT", entidad_tipo="rdd",
                      periodo="2026-07", servicio="gen", disponible_mw=3.0)]

    resultado = reconciliar_en_cascada(conn, [entrante], caps)

    assert resultado.capacidades[0].entidad_id == "R1001_VIEJO"


@pytest.mark.db
def test_no_cruza_distribuidoras(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_A", distribuidora="R1-001", codigo="A",
                    nombre="COMPARTIDA", tension_kv=66, lat=40.0, lon=-3.0),
    ])
    entrante = Subestacion(id="R1002_A", distribuidora="R1-002", codigo="A",
                           nombre="COMPARTIDA", tension_kv=66, lat=40.0, lon=-3.0)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1002_A"
    assert resultado.nuevas == 1


@pytest.mark.db
def test_la_tension_distingue_dos_posiciones_en_el_mismo_punto(conn):
    """Misma coordenada, dos niveles de tensión: son posiciones distintas, no la misma
    subestación duplicada."""
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1001_X_20", distribuidora="R1-001", codigo=None,
                    nombre="MISMO PUNTO", tension_kv=20, lat=40.1234, lon=-3.5678),
        Subestacion(id="R1001_X_66", distribuidora="R1-001", codigo=None,
                    nombre="MISMO PUNTO", tension_kv=66, lat=40.1234, lon=-3.5678),
    ])
    entrante = Subestacion(id="R1001_NUEVA_66", distribuidora="R1-001", codigo=None,
                           nombre="ST MISMO PUNTO", tension_kv=66,
                           lat=40.1234, lon=-3.5678)

    resultado = reconciliar_en_cascada(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1001_X_66"
    assert resultado.por_metodo["posicion"] == 1
