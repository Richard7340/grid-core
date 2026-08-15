"""Cada fila de un fichero de capacidad es una POSICIÓN dentro de la subestación.

Una subestación tiene varias posiciones, y dos de ellas pueden estar al mismo nivel de
tensión con datos distintos: en i-DE, ALI T3 y ALI T4 son dos transformadores de la
misma subestación a 13,2 kV, con la misma capacidad disponible (comparten bolsa) pero
distinta ocupación.

Antes de esto la clave primaria era (subestación, tipo, periodo, servicio), así que la
segunda posición pisaba a la primera con un ON CONFLICT DO UPDATE, sin avisar. UFD
llevaba meses guardando 679 de las 8.198 filas que leía de su Excel.
"""

import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_subestaciones


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    guardar_subestaciones(conn, [Subestacion(id="S1", distribuidora="R1-001", nombre="ALI")])
    yield conn
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()


def _posicion(identificador: str, nombre: str, ocupada: float) -> Capacidad:
    return Capacidad(
        entidad_id="S1",
        entidad_tipo="rdd",
        periodo="2026-08",
        servicio="gen",
        disponible_mw=6.21,
        ocupada_mw=ocupada,
        posicion=identificador,
        posicion_nombre=nombre,
    )


@pytest.mark.db
def test_dos_posiciones_de_la_misma_subestacion_conviven(bd):
    """El caso real: ALI T3 y ALI T4, misma subestación, misma tensión, mismo mes."""
    guardar_capacidad(
        bd,
        [
            _posicion("0101065005", "ALI T3", 0.3),
            _posicion("0101065007", "ALI T4", 0.0),
        ],
    )

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad")
        assert cur.fetchone()[0] == 2


@pytest.mark.db
def test_cada_posicion_conserva_su_ocupacion(bd):
    """Comparten capacidad disponible, pero cada una tiene la suya ocupada. Si una
    pisara a la otra, este dato sería el que perderíamos."""
    guardar_capacidad(
        bd,
        [
            _posicion("0101065005", "ALI T3", 0.3),
            _posicion("0101065007", "ALI T4", 0.0),
        ],
    )

    with bd.cursor() as cur:
        cur.execute(
            "SELECT posicion, posicion_nombre, ocupada_mw::float "
            "FROM red.capacidad ORDER BY posicion"
        )
        assert cur.fetchall() == [
            ("0101065005", "ALI T3", 0.3),
            ("0101065007", "ALI T4", 0.0),
        ]


@pytest.mark.db
def test_la_misma_posicion_dos_veces_sigue_siendo_una(bd):
    """La protección no se afloja: repetir una posición actualiza, no duplica."""
    guardar_capacidad(bd, [_posicion("0101065005", "ALI T3", 0.3)])
    guardar_capacidad(bd, [_posicion("0101065005", "ALI T3", 9.9)], rehacer=True)

    with bd.cursor() as cur:
        cur.execute("SELECT count(*), max(ocupada_mw)::float FROM red.capacidad")
        assert cur.fetchone() == (1, 9.9)


@pytest.mark.db
def test_una_fuente_sin_posiciones_sigue_funcionando_igual(bd):
    """e-distribución trae una fila por subestación y tensión, y no declara posición.
    Su dato tiene que entrar exactamente como antes."""
    guardar_capacidad(
        bd,
        [
            Capacidad(
                entidad_id="S1", entidad_tipo="rdd", periodo="2026-08",
                servicio="gen", disponible_mw=40.0,
            )
        ],
    )

    with bd.cursor() as cur:
        cur.execute("SELECT posicion, disponible_mw::float FROM red.capacidad")
        assert cur.fetchall() == [("", 40.0)]


@pytest.mark.db
def test_rehacer_no_deja_duplicados_del_dato_antiguo(bd):
    """Trampa encontrada al cargar i-DE de verdad.

    Los periodos cargados antes de que existiera la posición tienen la cadena vacía.
    Al rehacerlos con el fichero de la distribuidora, las filas nuevas traen posición y
    ya no chocan con las viejas: en vez de sustituirlas, convivían con ellas. 2025-12 se
    quedó con 5.982 registros donde debía tener 2.991.
    """
    guardar_capacidad(
        bd,
        [
            Capacidad(
                entidad_id="S1", entidad_tipo="rdd", periodo="2026-08",
                servicio="gen", disponible_mw=40.0,
            )
        ],
    )

    guardar_capacidad(
        bd,
        [
            _posicion("0101065005", "ALI T3", 0.3),
            _posicion("0101065007", "ALI T4", 0.0),
        ],
        rehacer=True,
    )

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad")
        assert cur.fetchone()[0] == 2
