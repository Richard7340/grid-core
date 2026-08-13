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


@pytest.mark.db
def test_no_toca_un_id_que_ya_existe_tal_cual(conn):
    """El caso que casi se cuela: AGUADULC existe a 20 kV y a 66 kV con el mismo código.

    Si la entrante ya trae un id que existe en la base, hay que dejarlo en paz. Emparejar
    solo por código haría que la fila de 66 kV se guardara con el id de la de 20 kV, y su
    capacidad sobrescribiría la que no era.
    """
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_58038225_20", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULC", tension_kv=20),
        Subestacion(id="R1299_58038225_66", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULC", tension_kv=66),
    ])

    entrante = Subestacion(id="R1299_58038225_66", distribuidora="R1-299",
                           codigo="58038225", nombre="AGUADULC", tension_kv=66)
    resultado = reconciliar(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1299_58038225_66"
    assert resultado.subestaciones[0].tension_kv == 66


@pytest.mark.db
def test_dos_entrantes_del_mismo_codigo_no_se_funden_en_la_unica_de_la_base(conn):
    """El caso simétrico del anterior, y este sí mordió con dato real.

    SORBAS llega cada mes a 132 kV y a 25 kV, pero el master solo la tenía a 132.
    La de 132 emparejaba bien y la de 25, al ver un único candidato por código, se
    reetiquetaba con ESE MISMO id: dos subestaciones distintas acababan siendo una,
    la segunda pisaba a la primera al guardar y su capacidad desaparecía en silencio.
    Un candidato ya reclamado por otra entrante deja de ser candidato.
    """
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_S_132", distribuidora="R1-299", codigo="S",
                    nombre="SORBAS", tension_kv=132),
    ])

    entrantes = [
        Subestacion(id="R1299_S_132", distribuidora="R1-299", codigo="S",
                    nombre="SORBAS", tension_kv=132),
        Subestacion(id="R1299_S_25", distribuidora="R1-299", codigo="S",
                    nombre="SORBAS", tension_kv=25),
    ]
    resultado = reconciliar(conn, entrantes)

    assert [s.id for s in resultado.subestaciones] == ["R1299_S_132", "R1299_S_25"]
    assert resultado.emparejadas == 1
    assert resultado.nuevas == 1


@pytest.mark.db
def test_no_adivina_cuando_hay_varias_tensiones_y_ninguna_coincide(conn):
    """Si el código existe con dos tensiones y la entrante no casa con ninguna, no se elige
    una al azar: se cuenta como ambigua y conserva su propio identificador."""
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_X_20", distribuidora="R1-299", codigo="X", nombre="A", tension_kv=20),
        Subestacion(id="R1299_X_66", distribuidora="R1-299", codigo="X", nombre="A", tension_kv=66),
    ])

    entrante = Subestacion(id="R1299_X_132", distribuidora="R1-299", codigo="X",
                           nombre="A", tension_kv=132)
    resultado = reconciliar(conn, [entrante])

    assert resultado.subestaciones[0].id == "R1299_X_132"
    assert resultado.ambiguas == 1
    assert resultado.emparejadas == 0
