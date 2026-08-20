"""La rejilla con la que se trae una capa oficial a casa.

Pedir España entera de una vez son cientos de megas en una respuesta, y hay servidores
que la cortan a medias sin avisar. Por recuadros, cada trozo es manejable y un fallo se
ve: si una celda falla, esa zona NO se descargó y no puede darse por cribada.
"""

from grid_core.capas.descarga_geom import (
    RECUADROS_ESPANA,
    ResumenDescarga,
    _peticion,
    rejilla,
)


def test_parte_un_recuadro_en_celdas():
    celdas = rejilla((0.0, 0.0, 2.0, 2.0), paso=1.0)

    assert len(celdas) == 4
    assert (0.0, 0.0, 1.0, 1.0) in celdas


def test_la_ultima_celda_no_se_sale_del_recuadro():
    """Con pasos que no dividen exacto, el borde se recorta en vez de desbordarse."""
    celdas = rejilla((0.0, 0.0, 2.5, 1.0), paso=1.0)

    assert max(c[2] for c in celdas) == 2.5


def test_la_rejilla_cubre_espana_y_canarias():
    assert len(RECUADROS_ESPANA) == 2
    peninsula, canarias = RECUADROS_ESPANA
    assert peninsula[0] < -9.0 and peninsula[2] > 4.0   # de Galicia a Menorca
    assert canarias[0] < -18.0 and canarias[3] < 30.0


def test_una_descarga_sin_incidencias_esta_completa():
    assert ResumenDescarga(capa="x", elementos=100, guardados=100).completa is True


def test_si_falla_una_celda_la_capa_no_esta_completa():
    """Una zona que no se descargó no puede darse por cribada."""
    resumen = ResumenDescarga(capa="x", incidencias=["(-6,38,-4,40): timeout"])

    assert resumen.completa is False


# --- La peticion por recuadro: un WFS y un ArcGIS REST hablan idiomas distintos ---
# El pipeline nacio hablando solo WFS-GeoJSON. Un ArcGIS REST no entiende ese dialecto
# (contesta con algo que ni siquiera es JSON), asi que la peticion hay que construirla
# segun el protocolo del servicio, no de una sola forma.


def test_la_peticion_wfs_mantiene_su_contrato():
    url = "https://geoserver.iepnb.es/geoserver/propiedad_montes/wfs"
    destino, params = _peticion("WFS", url, "propiedad_montes:propiedad_montes",
                                (-4.5, 43.0, -4.4, 43.1))

    assert destino == url
    assert params["service"] == "WFS"
    assert params["srsName"] == "EPSG:4326"
    assert "BBOX(geom,-4.5,43.0,-4.4,43.1" in params["CQL_FILTER"]


def test_la_peticion_arcgis_va_al_endpoint_query_y_pide_geojson():
    """ArcGIS sirve la capa en <servicio>/<id>/query, no por typeNames."""
    base = ("https://www.chsegura.es/arcgis/rest/services/ZONAS_INUNDABLES/"
            "Zonas_inundables_2025_zfp_determinadas_arpsis/MapServer")
    destino, params = _peticion("ArcGIS-REST", base, "0", (-1.5, 37.9, -1.3, 38.1))

    assert destino == base + "/0/query"
    assert params["f"] == "geojson"
    assert params["geometryType"] == "esriGeometryEnvelope"
    assert params["geometry"] == "-1.5,37.9,-1.3,38.1"


def test_la_peticion_arcgis_fuerza_4326_para_no_guardar_utm():
    """La mina: chsegura declara su geometria en EPSG:25830 (metros UTM). Si no se pide
    outSR=4326 explicito, f=json la devolveria en metros y ST_GeomFromGeoJSON la guardaria
    como si fueran grados: coordenadas en cientos de miles, fuera de Espana. Este test es
    el pestillo que impide reintroducir esa mina.
    """
    _, params = _peticion("ArcGIS-REST", "http://x/MapServer", "0", (-1.5, 37.9, -1.3, 38.1))

    assert str(params["inSR"]) == "4326"
    assert str(params["outSR"]) == "4326"
