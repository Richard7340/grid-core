from pathlib import Path

import pytest

from grid_core.ingesta.fuentes import FUENTES
from grid_core.ingesta.motor import ingerir_fichero
from grid_core.migraciones import aplicar_esquema

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    return conn


def test_las_fuentes_con_web_propia_estan_declaradas():
    assert set(FUENTES) == {"R1-001", "R1-299", "R1-002"}
    assert FUENTES["R1-299"].nombre == "e-distribución"


@pytest.mark.db
def test_ingiere_un_fichero_de_e_distribucion(bd):
    resumen = ingerir_fichero(
        bd,
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    assert resumen.subestaciones == 12
    assert resumen.capacidades == 12
    assert resumen.estado == "ok"

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion WHERE distribuidora = 'R1-299'")
        assert cur.fetchone()[0] == 12


@pytest.mark.db
def test_ingiere_ufd_pese_a_su_formato_distinto(bd):
    resumen = ingerir_fichero(
        bd,
        fuente=FUENTES["R1-002"],
        contenido=(FIXTURES / "ufd_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_01_R1-002_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    assert resumen.subestaciones == 12
    assert resumen.estado == "ok"


@pytest.mark.db
def test_las_dos_distribuidoras_conviven_en_el_mismo_periodo(bd):
    """Este es el caso que puede chocar: dos fuentes distintas, el mismo mes."""
    ingerir_fichero(
        bd, fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="a.csv", periodo="2026-08", servicio="gen",
    )
    resumen = ingerir_fichero(
        bd, fuente=FUENTES["R1-002"],
        contenido=(FIXTURES / "ufd_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="b.csv", periodo="2026-08", servicio="gen",
    )

    assert resumen.estado == "ok"
    assert resumen.capacidades == 12

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad WHERE periodo = '2026-08'")
        assert cur.fetchone()[0] == 24


@pytest.mark.db
def test_un_periodo_ya_presente_no_se_carga_dos_veces_ni_rompe(bd):
    """El master ya trae periodos que la web sigue publicando.

    Reencontrarse con uno no es un error del que haya que morirse: es lo normal.
    Se informa y se sigue, sin tocar el histórico ya cargado.
    """
    argumentos = dict(
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )
    ingerir_fichero(bd, **argumentos)

    resumen = ingerir_fichero(bd, **{**argumentos, "nombre_fichero": "otra_descarga.csv"})

    assert resumen.estado == "ya_cargado"
    assert resumen.capacidades == 0
    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad WHERE periodo = '2026-08'")
        assert cur.fetchone()[0] == 12  # ni una fila duplicada


@pytest.mark.db
def test_no_deja_constancia_de_ok_si_la_capacidad_no_llego_a_entrar(bd):
    """Anotar 'ok' antes de guardar hacía que el registro mintiera.

    Pasó de verdad con 2025-12: la carga quedó anotada como buena con 1.837 filas
    sin que entrara una sola capacidad, y como los pendientes se calculan mirando
    ese registro, ese mes no se habría reintentado nunca.
    """
    argumentos = dict(
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )
    ingerir_fichero(bd, **argumentos)

    # Otro fichero (huella distinta) con el mes que ya está: no puede quedar como 'ok'.
    ingerir_fichero(bd, **{
        **argumentos,
        "contenido": argumentos["contenido"] + b"\n",
        "nombre_fichero": "republicado.csv",
    })

    with bd.cursor() as cur:
        cur.execute("SELECT estado FROM red.carga WHERE fichero = 'republicado.csv'")
        assert cur.fetchone()[0] == "ya_cargado"
        cur.execute("SELECT count(*) FROM red.capacidad WHERE periodo = '2026-08'")
        assert cur.fetchone()[0] == 12


@pytest.mark.db
def test_deja_constancia_en_el_registro_de_cargas(bd):
    ingerir_fichero(
        bd,
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    with bd.cursor() as cur:
        cur.execute("SELECT fuente, filas, estado FROM red.carga")
        assert cur.fetchone() == ("R1-299", 12, "ok")


def test_ufd_usa_sus_paginas_en_espanol():
    """Riky se dio cuenta de que la web española publica más que la inglesa: su página
    de demanda tiene septiembre de 2025, que la inglesa no lista."""
    ufd = FUENTES["R1-002"]

    assert ufd.pagina_generacion == "https://www.ufd.es/generacion/"
    assert ufd.pagina_demanda == "https://www.ufd.es/demanda/"


def test_i_de_esta_declarada_aunque_su_web_este_caida():
    """i-DE es el 53% de la red española. Su web lleva doce días devolviendo 503 en todo
    el dominio, así que hoy la cubre la CNMC. Pero se deja declarada con las URLs que
    Riky confirmó, para que el ciclo mensual la intente y entre sola cuando levante."""
    ide = FUENTES["R1-001"]

    assert ide.nombre == "i-DE"
    assert "i-de.es" in ide.pagina_generacion
    assert "i-de.es" in ide.pagina_demanda


def test_estan_las_tres_grandes_mas_las_que_ya_iban():
    assert {"R1-001", "R1-002", "R1-299"} <= set(FUENTES)
