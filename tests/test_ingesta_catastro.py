"""El ingestor de Catastro: llenar la única fuente vacía del sistema.

La superficie disponible es el criterio que estaba apagado por no tener datos, y sin él el
motor no puede decidir si un proyecto cabe. Esto lo llena.

Tres cosas que el ingestor tiene que respetar:

- **Guardar en el mismo sistema de coordenadas que el resto.** Catastro publica en 25830,
  el sistema trabaja en 4326. Tener la mitad de las capas en un sistema y la otra mitad en
  otro es la receta para un cruce espacial silenciosamente equivocado.
- **Ser idempotente.** Se recarga cada vez que Catastro actualiza, y un municipio cargado
  dos veces no puede duplicar sus edificios.
- **Decir qué ha tirado.** Un edificio sin geometría o sin uso no se cuela sin más: se
  cuenta, porque el silencio es el modo de fallo que llevamos toda la sesión persiguiendo.
"""

import pytest

from grid_core.db import conectar
from grid_core.ingesta.catastro import ingerir_municipio
from grid_core.migraciones import aplicar_esquema

pytestmark = pytest.mark.db

# Agres, Alicante. Municipio pequeño y real: 663 edificios, 70 industriales. Se elige uno
# de verdad para que el test falle si Catastro cambia el formato, que es lo que debe pasar.
AGRES = "03003"
URL_AGRES = (
    "https://www.catastro.hacienda.gob.es/INSPIRE/Buildings/03/03003-AGRES/"
    "A.ES.SDGC.BU.03003.zip"
)


@pytest.fixture
def conn():
    with conectar() as c:
        aplicar_esquema(c)
        c.commit()
        yield c


@pytest.mark.red
def test_ingiere_un_municipio_real(conn):
    resumen = ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()

    assert resumen.guardados > 0


@pytest.mark.red
def test_los_edificios_quedan_consultables_por_uso(conn):
    ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM catastro.edificio "
            "WHERE municipio = %s AND uso = '3_industrial'",
            (AGRES,),
        )
        assert cur.fetchone()[0] > 0


@pytest.mark.red
def test_la_geometria_queda_en_el_sistema_del_resto_del_mundo(conn):
    """Si se guardara en 25830, cruzarla con los nudos daría resultados absurdos."""
    ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT ST_SRID(geom) FROM catastro.edificio WHERE municipio = %s",
            (AGRES,),
        )
        assert [s for (s,) in cur.fetchall()] == [4326]


@pytest.mark.red
def test_la_cubierta_guardada_no_es_la_superficie_construida(conn):
    """El error que duplicaría la potencia instalable, comprobado en la base."""
    ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM catastro.edificio "
            "WHERE municipio = %s AND construida_m2 IS NOT NULL "
            "AND abs(cubierta_m2 - construida_m2) > 1",
            (AGRES,),
        )
        assert cur.fetchone()[0] > 0, "sospechoso: ninguna difiere, ¿se guardó la misma?"


@pytest.mark.red
def test_ingerir_dos_veces_no_duplica(conn):
    """Se recarga cada vez que Catastro actualiza: no puede acumular."""
    ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM catastro.edificio WHERE municipio = %s", (AGRES,))
        antes = cur.fetchone()[0]

    ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM catastro.edificio WHERE municipio = %s", (AGRES,))
        assert cur.fetchone()[0] == antes


@pytest.mark.red
def test_el_resumen_dice_que_se_ha_descartado(conn):
    """Un edificio sin geometría no se cuela en silencio: se cuenta."""
    resumen = ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()

    assert resumen.leidos == resumen.guardados + resumen.sin_geometria


@pytest.mark.red
def test_las_areas_salen_en_metros_no_en_grados(conn):
    """Calcular sobre 4326 sin geografía daría áreas de 0,0000001: hay que mirarlo."""
    ingerir_municipio(conn, AGRES, URL_AGRES)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT max(cubierta_m2) FROM catastro.edificio WHERE municipio = %s",
            (AGRES,),
        )
        mayor = float(cur.fetchone()[0])

    # Un edificio industrial de un pueblo mide cientos de metros cuadrados, no millonésimas.
    assert 50 < mayor < 500_000
