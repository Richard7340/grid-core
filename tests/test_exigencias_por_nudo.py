"""Qué exige la red en CADA nudo, cruzando códigos de red con la red real.

El atajo que todo el mercado usa es quedarse por debajo de un umbral de potencia. Este
módulo mide si eso sirve de algo, y la respuesta depende del nudo: donde la tensión ya
fuerza el tipo D, recortar potencia no quita ningún requisito.
"""

import pytest

from grid_core.db import conectar_a_la_viva
from grid_core.red.exigencias_por_nudo import (
    donde_importa_la_potencia, reparto_por_categoria,
)

pytestmark = pytest.mark.db


@pytest.fixture
def conn():
    """La red REAL, en solo lectura.

    Estas comprobaciones no valen contra una base vacía: preguntan cuántos nudos quedan
    forzados a tipo D por su tensión, y sin nudos la respuesta sería «cero de cero», que
    pasa en verde sin haber medido nada.

    Tampoco aplica el esquema ni vuelca configuración, aunque antes lo hiciera: una
    auditoría que escribe en producción puede romper lo que venía a vigilar, y además
    chocaba con las cargas largas y reventaba la suite entera.
    """
    with conectar_a_la_viva() as c:
        yield c
        c.rollback()


def test_una_potencia_pequena_no_evita_el_tipo_d_en_alta_tension(conn):
    """La tensión manda sobre la potencia: es lo que rompe el atajo de los 4,9 MW."""
    r = reparto_por_categoria(conn, potencia_mw=4.9)

    assert r.nudos.get("D", 0) > 0


def test_subir_de_cinco_megavatios_cambia_la_categoria_solo_donde_puede(conn):
    """Los mismos nudos de baja tensión pasan de B a C; los de alta siguen en D."""
    pequeno = reparto_por_categoria(conn, potencia_mw=4.9)
    grande = reparto_por_categoria(conn, potencia_mw=10)

    assert pequeno.nudos.get("B", 0) == grande.nudos.get("C", 0)
    assert pequeno.nudos.get("D") == grande.nudos.get("D")


def test_el_total_de_nudos_no_depende_de_la_potencia(conn):
    """Cambia el reparto, no cuántos nudos hay: si cambiara, la consulta estaría mal."""
    assert (
        reparto_por_categoria(conn, potencia_mw=4.9).total_nudos
        == reparto_por_categoria(conn, potencia_mw=10).total_nudos
    )


def test_en_la_mayoria_de_los_nudos_la_potencia_ya_no_decide(conn):
    """Medido sobre la red real: el tipo D forzoso domina."""
    r = donde_importa_la_potencia(conn)

    assert r["nudos_tipo_d_forzoso"] > r["nudos_donde_la_potencia_decide"]
    assert 0 < r["pct_donde_la_potencia_decide"] < 50


def test_avisa_de_que_recortar_potencia_puede_no_servir_de_nada(conn):
    """El aviso va en el resultado: sin él, el número se lee al revés."""
    r = donde_importa_la_potencia(conn)

    assert "no ahorra" in r["aviso"]


def test_los_margenes_se_reparten_igual_que_los_nudos(conn):
    """Si un nudo entra en una categoría, su margen entra con él."""
    r = reparto_por_categoria(conn, potencia_mw=10)

    assert set(r.nudos) == set(r.margen_mw)
    assert all(v >= 0 for v in r.margen_mw.values())
