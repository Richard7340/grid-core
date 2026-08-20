"""La geometría del edificio al entrar en la base: multipolígono con sus huecos.

El parser ya lee todas las partes de una huella y descuenta los patios (ver
`test_catastro_edificios.py`). Falta que eso llegue ENTERO a PostGIS. Si el WKT que se
escribe se quedara con la primera parte, o metiera los patios como si fueran cuerpos
macizos, el área guardada volvería a estar mal aunque el parser estuviera bien: el error
se habría mudado de sitio, no corregido.

El contraste vuelve a ser el mismo y por la misma razón: el área la calcula PostGIS sobre
la geometría escrita, no nuestro código sobre sus propias coordenadas.
"""

import pathlib

import pytest

from grid_core.catastro.edificio import area_de_cubierta_m2, leer_edificios_gml
from grid_core.ingesta.catastro import _wkt_del_contorno

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "catastro"

# refcat real -> área de la huella según PostGIS sobre el XML oficial del WFS (20-ago-2026)
REALES = {
    "edificio_1_parte.gml": 2584.71,
    "edificio_3_partes.gml": 8545.51,
    "edificio_7_partes.gml": 23097.65,
    "edificio_42_partes.gml": 31251.10,
    "edificio_8_patios.gml": 9905.95,
}


def _real(nombre):
    return leer_edificios_gml((FIXTURES / nombre).read_text(encoding="utf-8"))[0]


def test_el_wkt_declara_todas_las_partes_como_multipoligono():
    """Un edificio de tres cuerpos no puede viajar a la base como un polígono suelto."""
    wkt = _wkt_del_contorno(_real("edificio_3_partes.gml").contorno)

    assert wkt.startswith("MULTIPOLYGON")


def test_el_wkt_lleva_los_patios_como_huecos():
    """Ocho patios son ocho anillos interiores, no ocho polígonos más."""
    edificio = _real("edificio_8_patios.gml")

    wkt = _wkt_del_contorno(edificio.contorno)

    # un polígono con 1 exterior + 8 huecos: nueve anillos dentro de un solo paréntesis
    assert wkt.count("((") == 1
    assert wkt.count("),(") == 8


@pytest.mark.db
@pytest.mark.parametrize("fixture,area_oficial", sorted(REALES.items()))
def test_el_area_de_la_geometria_escrita_cuadra_con_el_catastro(conn, fixture, area_oficial):
    """La prueba de verdad: lo que se guarda mide lo que mide la parcela oficial."""
    edificio = _real(fixture)

    with conn.cursor() as cur:
        cur.execute(
            "SELECT ST_Area(ST_GeomFromText(%s)), ST_IsValid(ST_GeomFromText(%s))",
            (_wkt_del_contorno(edificio.contorno), _wkt_del_contorno(edificio.contorno)),
        )
        area, valida = cur.fetchone()

    assert valida, f"{fixture}: PostGIS considera inválida la geometría escrita"
    assert area == pytest.approx(area_oficial, rel=0.001)
    # y lo que se guarda en la columna cubierta_m2 dice lo mismo que la geometría
    assert area_de_cubierta_m2(edificio) == pytest.approx(area, rel=0.001)


@pytest.mark.db
def test_la_columna_admite_edificios_de_varias_partes(conn):
    """El esquema declaraba `Polygon`: una nave de tres cuerpos no cabía por definición.

    Este test corre sobre una base que YA existía con la columna antigua, así que de paso
    prueba la migración: aplicar el esquema tiene que convertirla, no fallar ni dejarla
    como estaba. Es el caso real, porque la base de trabajo lleva un millón de filas.
    """
    from grid_core.migraciones import aplicar_esquema

    aplicar_esquema(conn)
    conn.commit()
    edificio = _real("edificio_3_partes.gml")

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO catastro.edificio (referencia, municipio, uso, cubierta_m2, geom)
            VALUES (%s, %s, %s, %s, ST_Transform(ST_SetSRID(ST_GeomFromText(%s), 25830), 4326))
            """,
            ("ES.TEST.MULTI", "03065", "3_industrial", area_de_cubierta_m2(edificio),
             _wkt_del_contorno(edificio.contorno)),
        )
        cur.execute("SELECT GeometryType(geom) FROM catastro.edificio WHERE referencia = 'ES.TEST.MULTI'")
        assert cur.fetchone()[0] == "MULTIPOLYGON"
