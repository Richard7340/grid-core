"""Los códigos de red, en la base y consultables.

Que estén en un JSON sirve para calcular; que estén en la base sirve para CRUZARLOS con
los nudos. La categoría depende de la tensión del punto de conexión, así que la misma
potencia en dos nudos distintos puede caer en categorías distintas: eso solo se puede
responder con una consulta, no con un fichero.
"""

import pytest

from grid_core.db import conectar
from grid_core.migraciones import aplicar_esquema
from grid_core.red.deposito_codigos import volcar_codigos_red

pytestmark = pytest.mark.db


@pytest.fixture
def conn():
    with conectar() as c:
        aplicar_esquema(c)
        volcar_codigos_red(c)
        c.commit()
        yield c


def test_estan_las_dos_tablas_de_umbrales(conn):
    """Península e insular son tablas distintas, no una con excepciones."""
    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT ambito FROM codigos_red.umbral")
        assert {a for (a,) in cur.fetchall()} == {"peninsular", "no_peninsular"}


def test_el_umbral_insular_de_tipo_c_es_mas_bajo(conn):
    """1 MW frente a 5. Un proyecto insular sube de categoría mucho antes."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT ambito, pmax_min_mw FROM codigos_red.umbral WHERE categoria = 'C'"
        )
        por_ambito = dict(cur.fetchall())

    assert por_ambito["no_peninsular"] < por_ambito["peninsular"]


def test_la_categoria_d_no_tiene_techo(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT pmax_max_mw FROM codigos_red.umbral "
            "WHERE categoria = 'D' AND ambito = 'peninsular'"
        )
        assert cur.fetchone()[0] is None


def test_se_puede_preguntar_que_exige_una_categoria(conn):
    """Es la consulta que hará la plataforma: dime qué le toca a un tipo C."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT nombre FROM codigos_red.requisito WHERE 'C' = ANY(categorias)"
        )
        nombres = {n for (n,) in cur.fetchall()}

    assert "mrpf" in nombres
    assert "huecos_de_tension" in nombres


def test_se_puede_separar_lo_que_cuesta_dinero(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT nombre FROM codigos_red.requisito WHERE capex")
        con_capex = {n for (n,) in cur.fetchall()}

    assert "capacidad_de_reactiva" in con_capex
    assert "rangos_de_frecuencia" not in con_capex


def test_los_requisitos_con_fecha_conservan_desde_cuando(conn):
    """El tipo A no soportaba huecos hasta el 12/05/2026: la fecha es el dato."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT desde FROM codigos_red.requisito WHERE nombre = 'huecos_de_tension'"
        )
        assert cur.fetchone()[0] is not None


def test_estan_los_tres_escalones_de_coste(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT nombre FROM codigos_red.escalon")
        assert {n for (n,) in cur.fetchall()} == {
            "reactiva_regimen_completo", "centro_de_control", "telemedidas",
        }


def test_el_escalon_de_la_reactiva_no_coincide_con_ninguna_frontera(conn):
    """15 MW cae DENTRO del tipo C: por eso encarece sin cambiar la letra."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT umbral_mw FROM codigos_red.escalon "
            "WHERE nombre = 'reactiva_regimen_completo'"
        )
        umbral = cur.fetchone()[0]
        cur.execute(
            "SELECT pmax_min_mw, pmax_max_mw FROM codigos_red.umbral "
            "WHERE categoria = 'C' AND ambito = 'peninsular'"
        )
        minimo, maximo = cur.fetchone()

    assert minimo < umbral < maximo


def test_cada_requisito_conserva_su_norma_y_su_articulo(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM codigos_red.requisito "
            "WHERE norma IS NULL OR articulo IS NULL OR norma = '' OR articulo = ''"
        )
        assert cur.fetchone()[0] == 0


def test_volcar_dos_veces_no_duplica(conn):
    """El volcado se repite cada vez que cambia la norma: tiene que ser idempotente."""
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM codigos_red.requisito")
        antes = cur.fetchone()[0]

    volcar_codigos_red(conn)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM codigos_red.requisito")
        assert cur.fetchone()[0] == antes
