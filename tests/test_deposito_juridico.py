"""Autoconsumo, comunidades energéticas y expropiación, en la base y consultables.

Que estén en JSON sirve para calcular. Que estén en la base sirve para CRUZARLOS con la
geografía: el radio de proximidad se traza desde un punto, la zona de reto demográfico se
resuelve contra el padrón, y el umbral de acuerdos previos depende de la comunidad donde
caiga el nudo. Nada de eso se puede hacer desde un fichero.
"""

import pytest

from grid_core.db import conectar
from grid_core.migraciones import aplicar_esquema
from grid_core.comandos.deposito_juridico import volcar_juridico

pytestmark = pytest.mark.db


@pytest.fixture
def conn():
    with conectar() as c:
        aplicar_esquema(c)
        volcar_juridico(c)
        c.commit()
        yield c


# ---------------------------------------------------------------------------
# Autoconsumo: los criterios que el mapa tiene que poder pintar
# ---------------------------------------------------------------------------

def test_el_radio_grande_esta_en_la_base_con_su_tope_de_potencia(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT distancia_max_m, potencia_max_mw, tecnologias
            FROM autoconsumo.criterio_proximidad WHERE clave = 'distancia_5000'
        """)
        distancia, potencia, tecnologias = cur.fetchone()

    assert distancia == 5000
    assert float(potencia) == 5.0
    assert set(tecnologias) == {"FV", "EOL"}


def test_el_criterio_de_mas_alcance_no_es_de_distancia(conn):
    """Compartir centro de transformación no tiene límite de metros ni de potencia."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT distancia_max_m, potencia_max_mw
            FROM autoconsumo.criterio_proximidad
            WHERE clave = 'mismo_centro_de_transformacion'
        """)
        assert cur.fetchone() == (None, None)


def test_se_puede_preguntar_que_criterios_sirven_a_un_proyecto(conn):
    """Es la consulta que hará el mapa: dame las vías de una FV de 3 MW."""
    with conn.cursor() as cur:
        cur.execute("""
            SELECT clave FROM autoconsumo.criterio_proximidad
            WHERE (potencia_max_mw IS NULL OR potencia_max_mw >= %s)
              AND (cardinality(tecnologias) = 0 OR %s = ANY(tecnologias))
        """, (3.0, "FV"))
        claves = {c for (c,) in cur.fetchall()}

    assert "distancia_5000" in claves
    assert "mismo_centro_de_transformacion" in claves


def test_un_almacenamiento_no_entra_por_el_radio_grande(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT clave FROM autoconsumo.criterio_proximidad
            WHERE cardinality(tecnologias) = 0 OR %s = ANY(tecnologias)
        """, ("BESS",))
        claves = {c for (c,) in cur.fetchall()}

    assert "distancia_5000" not in claves


def test_los_tres_regimenes_por_potencia_estan_cargados(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM autoconsumo.regimen")
        assert cur.fetchone()[0] == 3


def test_el_corte_de_la_compensacion_esta_en_cien_kilovatios(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT potencia_max_kw FROM autoconsumo.regimen
            WHERE compensacion_simplificada
        """)
        assert float(cur.fetchone()[0]) == 100.0


# ---------------------------------------------------------------------------
# Comunidades energéticas
# ---------------------------------------------------------------------------

def test_la_figura_ciudadana_consta_como_no_operativa(conn):
    """Su artículo remite a un reglamento que no existe: eso tiene que verse en la base."""
    with conn.cursor() as cur:
        cur.execute("SELECT operativa FROM autoconsumo.figura_comunitaria WHERE clave='CCE'")
        assert cur.fetchone()[0] is False


def test_solo_la_de_renovables_exige_proximidad(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT clave, exige_proximidad, proximidad_km
            FROM autoconsumo.figura_comunitaria ORDER BY clave
        """)
        por_clave = {c: (p, km) for c, p, km in cur.fetchall()}

    assert por_clave["CER"] == (True, 25)
    assert por_clave["CCE"][0] is False


def test_se_puede_preguntar_que_comunidades_ayudan_en_poligonos(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT comunidad FROM autoconsumo.normativa_comunitaria
            WHERE poligono_industrial
        """)
        assert "Galicia" in {c for (c,) in cur.fetchall()}


def test_se_puede_preguntar_donde_se_cede_suelo_publico_sin_concurso(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT comunidad FROM autoconsumo.normativa_comunitaria
            WHERE suelo_publico = 'directo'
        """)
        assert "Cataluña" in {c for (c,) in cur.fetchall()}


# ---------------------------------------------------------------------------
# Suelo: quién puede expropiar
# ---------------------------------------------------------------------------

def test_el_almacenamiento_consta_como_que_no_puede_expropiar(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT puede FROM suelo.facultad_expropiar WHERE tecnologia='BESS'")
        assert cur.fetchone()[0] is False


def test_una_laguna_legal_se_guarda_como_nula_no_como_falsa(conn):
    """NULL y false dicen cosas distintas: uno es «no» y el otro «la ley no lo resuelve»."""
    with conn.cursor() as cur:
        cur.execute("SELECT puede FROM suelo.facultad_expropiar WHERE tecnologia='BESS_HIB'")
        assert cur.fetchone()[0] is None


def test_el_umbral_de_cataluna_es_mas_alto_que_el_estatal(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT comunidad, pct_superficie FROM suelo.umbral_acuerdo_previo
            WHERE 'FV' = ANY(tecnologias) ORDER BY pct_superficie DESC
        """)
        filas = cur.fetchall()

    assert filas[0][0] == "Cataluña"
    assert float(filas[0][1]) == 85.0


def test_castilla_y_leon_mide_ademas_fincas(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT pct_fincas FROM suelo.umbral_acuerdo_previo
            WHERE comunidad = 'Castilla y León'
        """)
        assert float(cur.fetchone()[0]) == 50.0


# ---------------------------------------------------------------------------
# Higiene del volcado
# ---------------------------------------------------------------------------

def test_volcar_dos_veces_no_duplica(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM autoconsumo.criterio_proximidad")
        antes = cur.fetchone()[0]

    volcar_juridico(conn)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM autoconsumo.criterio_proximidad")
        assert cur.fetchone()[0] == antes


def test_todo_dato_conserva_su_norma(conn):
    with conn.cursor() as cur:
        for tabla in ("autoconsumo.criterio_proximidad", "autoconsumo.regimen",
                      "suelo.facultad_expropiar", "suelo.umbral_acuerdo_previo"):
            cur.execute(f"SELECT count(*) FROM {tabla} WHERE norma IS NULL OR norma = ''")
            assert cur.fetchone()[0] == 0, f"{tabla} tiene filas sin norma"
