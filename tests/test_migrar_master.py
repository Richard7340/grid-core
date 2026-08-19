from pathlib import Path

import pytest

from grid_core.comandos.migrar_master import migrar
from grid_core.migraciones import aplicar_esquema

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"
FIXTURE_COLGANTE = Path(__file__).parent / "fixtures" / "master_v22_nudo_colgante.json"


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE red.capacidad, red.capacidad_rdt, red.margen_criterio_rdt, "
            "red.subestacion, red.nudo_rdt, red.carga CASCADE"
        )
    conn.commit()
    yield conn
    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE red.capacidad, red.capacidad_rdt, red.margen_criterio_rdt, "
            "red.subestacion, red.nudo_rdt, red.carga CASCADE"
        )
    conn.commit()


@pytest.mark.db
def test_migra_entidades_y_capacidad(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.subestaciones == 3
    assert resumen.nudos == 3
    # Solo cuenta la capacidad de las subestaciones (rdd): gen + dem. La capacidad
    # del nudo de transporte AIALA 220 en este fixture trae un esquema que no es el
    # real de REE (capacidad[periodo] en vez de capacidad[servicio][periodo]), así
    # que ya no se cuela aquí; queda como "no interpretada".
    assert resumen.capacidades == 2


@pytest.mark.db
def test_repara_las_coordenadas_que_faltan(bd):
    resumen = migrar(bd, FIXTURE)

    # Dos: R1299_SINCOORD y la copia AMBIGUA que la fixture añade para el caso ambiguo.
    assert resumen.coordenadas_reparadas == 2

    with bd.cursor() as cur:
        cur.execute("SELECT ST_Y(geom) FROM red.subestacion WHERE id = 'R1299_SINCOORD'")
        lat = cur.fetchone()[0]

    assert 37.0 < lat < 38.5


@pytest.mark.db
def test_repara_la_ccaa_que_falta(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.ccaa_reparadas == 3

    with bd.cursor() as cur:
        cur.execute("SELECT ccaa FROM red.subestacion WHERE id = 'R1001_25740000'")
        assert cur.fetchone()[0] == "País Vasco"


@pytest.mark.db
def test_el_boletin_sale_limpio_tras_reparar(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.boletin.sin_coordenadas == 0


@pytest.mark.db
def test_no_se_atraganta_con_un_nudo_que_no_existe(bd):
    """El master real declara nudos que no están en `nudos_rdt` (1.127 subestaciones).

    Son nudos de transporte que la distribuidora nombra pero que REE no publica en su
    lista de capacidad. La clave ajena no los admite, así que la referencia se guarda
    como texto declarado y el enlace queda a NULL. Nada se pierde y el hueco se cuenta.
    """
    resumen = migrar(bd, FIXTURE_COLGANTE)

    assert resumen.referencias_huerfanas == 1

    with bd.cursor() as cur:
        cur.execute(
            "SELECT nudo_rdt_id, nudo_rdt_declarado FROM red.subestacion "
            "WHERE id = 'R1299_COLGANTE'"
        )
        assert cur.fetchone() == (None, "FANTASMA 400")

        cur.execute(
            "SELECT nudo_rdt_id, nudo_rdt_declarado FROM red.subestacion "
            "WHERE id = 'R1001_25740000'"
        )
        assert cur.fetchone() == ("AIALA 220", "AIALA 220")


def test_las_coordenadas_que_no_se_pueden_reparar_se_cuentan():
    """Antes se tragaban con un `pass` y la subestación desaparecía del mapa en silencio.

    Es el mismo patrón que perdió cuatro provincias en el ATOM de Catastro y 197 nudos en
    el cruce de nombres de comunidad: un dato que se cae sin ruido. Contarlo no arregla el
    huso desconocido, pero evita que la ausencia se lea como inexistencia.
    """
    from grid_core.comandos.migrar_master import Resumen

    assert "coordenadas_sin_reparar" in Resumen.__dataclass_fields__


@pytest.mark.db
def test_enlaza_la_subestacion_que_no_nombra_su_nudo_pero_el_nudo_si_la_nombra(bd):
    """R1299_SINCOORD no declara nudo; AIALA 220 la lista entre las suyas.

    Leer solo el lado de la subestación dejaba sin enlazar a la mayoría de la red, y sin
    enlace no se puede decir de qué nudo de transporte cuelga ni qué margen tiene.
    """
    migrar(bd, FIXTURE)

    with bd.cursor() as cur:
        cur.execute("SELECT nudo_rdt_id FROM red.subestacion WHERE id = 'R1299_SINCOORD'")
        assert cur.fetchone()[0] == "AIALA 220"


@pytest.mark.db
def test_guarda_la_coordenada_del_nudo_de_transporte(bd):
    migrar(bd, FIXTURE)

    with bd.cursor() as cur:
        cur.execute(
            "SELECT ST_Y(geom), ST_X(geom) FROM red.nudo_rdt WHERE id = 'AIALA 220'"
        )
        lat, lon = cur.fetchone()
        assert (float(lat), float(lon)) == (pytest.approx(43.083669), pytest.approx(-3.011056))


@pytest.mark.db
def test_canta_el_conflicto_cuando_los_dos_lados_no_dicen_lo_mismo(bd):
    """R1001_25740000 declara colgar de AIALA 220, y PROMEDIADO 400 la reclama suya.

    Uno de los dos está mal y no se puede saber cuál desde aquí. Gana lo que declara la
    subestación, porque lo publica la distribuidora que la opera, pero el desacuerdo se
    cuenta: una contradicción que se resuelve en silencio es una contradicción que nunca
    se corrige.
    """
    resumen = migrar(bd, FIXTURE)

    assert resumen.enlaces_en_conflicto == 1
    with bd.cursor() as cur:
        cur.execute("SELECT nudo_rdt_id FROM red.subestacion WHERE id = 'R1001_25740000'")
        assert cur.fetchone()[0] == "AIALA 220"


@pytest.mark.db
def test_puede_actualizar_solo_las_entidades_sin_tocar_el_historico(bd):
    """Reparar la ubicación de un nudo no debería exigir reescribir la capacidad.

    El histórico de capacidad es inmutable a propósito. Sin esta vía, arreglar una
    coordenada obligaba a pasar por `--rehacer`, que reescribe meses ya cerrados: un
    riesgo enorme para un cambio que no los toca.
    """
    migrar(bd, FIXTURE)
    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad")
        antes = cur.fetchone()[0]
        cur.execute("UPDATE red.nudo_rdt SET geom = NULL WHERE id = 'AIALA 220'")
    bd.commit()

    resumen = migrar(bd, FIXTURE, solo_entidades=True)

    assert resumen.capacidades == 0
    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad")
        assert cur.fetchone()[0] == antes
        cur.execute("SELECT geom IS NOT NULL FROM red.nudo_rdt WHERE id = 'AIALA 220'")
        assert cur.fetchone()[0] is True


@pytest.mark.db
def test_la_base_guarda_de_donde_sale_la_coordenada_del_nudo(bd):
    """REE no publica dónde están sus nudos: todas las coordenadas son reconstruidas.

    Sin la procedencia en la propia fila, un punto tomado de OpenStreetMap y el centro
    de masas de 88 subestaciones se consultan igual y valen lo mismo, que es falso.
    """
    migrar(bd, FIXTURE, solo_entidades=True)

    with bd.cursor() as cur:
        cur.execute(
            "SELECT coord_origen, coord_muestras FROM red.nudo_rdt WHERE id = 'AIALA 220'"
        )
        assert cur.fetchone() == ("gridkit", 1)
        cur.execute(
            "SELECT coord_origen, coord_muestras FROM red.nudo_rdt WHERE id = 'PROMEDIADO 400'"
        )
        assert cur.fetchone() == ("centroide_rdd", 88)


@pytest.mark.db
def test_la_migracion_del_master_deja_constancia_de_su_propia_carga(bd):
    """El master es dato de segunda mano y eso tiene que constar.

    Su capacidad no la bajamos de REE ni de la distribuidora: viene de un JSON armado
    antes. Sin registrarlo, esas filas parecen tan oficiales como las descargadas del
    fichero original, y no hay forma de saber contra qué compararlas.
    """
    resumen = migrar(bd, FIXTURE)

    with bd.cursor() as cur:
        cur.execute(
            "SELECT fichero, estado FROM red.carga WHERE fuente = 'master' AND servicio = 'rdd'"
        )
        fichero, estado = cur.fetchone()
        assert fichero == "master_v22_muestra.json"
        assert estado == "ok"
        cur.execute("SELECT count(*) FROM red.capacidad WHERE carga_id IS NULL")
        assert cur.fetchone()[0] == 0
    assert resumen.capacidades > 0


@pytest.mark.db
def test_las_subestaciones_y_los_nudos_saben_de_que_carga_vienen(bd):
    """Una subestación sin procedencia no se puede contrastar con el fichero oficial.

    Es la entidad sobre la que se apoya todo lo demás: su coordenada decide dónde se
    dibuja el anillo, y su enlace decide de qué nudo se lee el margen. Si no se sabe de
    dónde salió, no hay forma de comprobar ninguna de las dos cosas.
    """
    migrar(bd, FIXTURE)

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion WHERE carga_id IS NULL")
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT count(*) FROM red.nudo_rdt WHERE carga_id IS NULL")
        assert cur.fetchone()[0] == 0
        cur.execute(
            "SELECT c.fuente, c.fichero FROM red.subestacion s JOIN red.carga c "
            "ON c.id = s.carga_id LIMIT 1"
        )
        assert cur.fetchone() == ("master", "master_v22_muestra.json")
