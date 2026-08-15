"""Preguntar a una capa si un punto está afectado, y saber si la respuesta vale.

La regla de este módulo: un cero nunca se devuelve a secas. Hay tres maneras muy
distintas de no encontrar nada, y confundirlas arruina una prefactibilidad:

- el servicio respondió y el punto está limpio          -> "sin afección"
- el servicio respondió pero la consulta estaba mal     -> no se sabe
- el servicio no contestó                               -> no se sabe

Solo la primera permite escribir "sin afección" en un informe. Las otras dos obligan a
decir que no se pudo comprobar, que es la verdad.
"""

import pytest

from grid_core.capas.consulta import Respuesta, interpretar, punto_cql

# Doñana: si una consulta de Red Natura sobre este punto vuelve vacía, la consulta está
# mal, no el dato. Es el canario de este módulo.
DONANA = (-6.45, 37.00)


def test_el_punto_lleva_el_srid_declarado():
    """Sin SRID, WFS 2.0.0 espera (latitud, longitud) y devuelve cero sin dar error."""
    assert punto_cql(-6.45, 37.00) == "SRID=4326;POINT(-6.45 37.0)"


def test_un_hallazgo_es_afeccion_confirmada():
    respuesta = interpretar(200, '{"features": [{"properties": {"nombre": "Doñana"}}]}')

    assert respuesta.estado == "afectado"
    assert respuesta.cuantos == 1
    assert respuesta.es_concluyente is True


def test_una_respuesta_vacia_y_valida_es_ausencia_confirmada():
    respuesta = interpretar(200, '{"features": []}')

    assert respuesta.estado == "sin_afeccion"
    assert respuesta.es_concluyente is True


def test_un_error_del_servicio_no_es_ausencia():
    """El caso peligroso: 200 con la excepción dentro. Parece vacío y no lo es."""
    respuesta = interpretar(
        200, '<ServiceExceptionReport><ServiceException>capa desconocida</ServiceException>'
    )

    assert respuesta.estado == "no_concluyente"
    assert respuesta.es_concluyente is False


def test_un_fallo_http_tampoco_es_ausencia():
    respuesta = interpretar(503, "")

    assert respuesta.estado == "no_concluyente"
    assert respuesta.es_concluyente is False
    assert "503" in respuesta.detalle


def test_una_respuesta_ilegible_no_se_da_por_limpia():
    respuesta = interpretar(200, "<html><body>Servicio en mantenimiento</body></html>")

    assert respuesta.es_concluyente is False


def test_solo_lo_concluyente_puede_escribirse_en_un_informe():
    assert Respuesta(estado="sin_afeccion").apto_para_informe is True
    assert Respuesta(estado="afectado").apto_para_informe is True
    assert Respuesta(estado="no_concluyente").apto_para_informe is False


@pytest.mark.red
def test_donana_sale_afectada_de_verdad():
    """Prueba contra el servidor real del ministerio. Si esto falla, o han cambiado el
    servicio o hemos roto la consulta; en ningún caso significa que Doñana haya dejado
    de ser Red Natura 2000."""
    from grid_core.capas.consulta import consultar_wfs

    respuesta = consultar_wfs(
        "https://geoserver.iepnb.es/geoserver/RN2000/rn2000/wfs", "RN2000:rn2000", *DONANA
    )

    assert respuesta.estado == "afectado"
    assert respuesta.cuantos >= 1
