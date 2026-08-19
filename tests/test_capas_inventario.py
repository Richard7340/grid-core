"""Qué capas sirve de verdad cada canal vectorial, que no son las del WMS.

Un servicio puede publicar doscientas capas por WMS y solo veinte por WFS, y son las
veinte las únicas que se pueden descargar o intersecar. Inventariar el WMS y creer que
eso es lo descargable lleva a planificar sobre capas que no existen por ese canal.

Y hace falta algo más que el nombre: para consultar un ArcGIS hay que saber el índice
numérico de la capa, porque la query va a `/MapServer/{id}/query`. Sin ese número el
canal está localizado pero no se puede usar.
"""

import json

import pytest

from grid_core.capas.inventario import (
    capas_de_arcgis,
    capas_de_wfs,
    inventariar_canales,
)
from grid_core.migraciones import aplicar_esquema

CAPACIDADES_WFS = b"""<?xml version="1.0" encoding="UTF-8"?>
<wfs:WFS_Capabilities version="2.0.0"
    xmlns:wfs="http://www.opengis.net/wfs/2.0"
    xmlns:ows="http://www.opengis.net/ows/1.1">
  <wfs:FeatureTypeList>
    <wfs:FeatureType>
      <wfs:Name>mnt:montes_utilidad_publica</wfs:Name>
      <wfs:Title>Montes de Utilidad Publica</wfs:Title>
    </wfs:FeatureType>
    <wfs:FeatureType>
      <wfs:Name>urb:clasificacion_suelo</wfs:Name>
      <wfs:Title>Clasificacion del suelo (PGOU)</wfs:Title>
    </wfs:FeatureType>
  </wfs:FeatureTypeList>
</wfs:WFS_Capabilities>"""

ARCGIS = json.dumps({
    "currentVersion": 11.1,
    "layers": [
        {"id": 0, "name": "Montes de Utilidad Publica", "type": "Feature Layer"},
        {"id": 1, "name": "Limite provincial", "type": "Feature Layer"},
        {"id": 2, "name": "Ortofoto 2024", "type": "Raster Layer"},
    ],
}).encode()


def test_saca_los_tipos_de_entidad_de_un_wfs():
    capas = capas_de_wfs(CAPACIDADES_WFS)

    assert [c.ref for c in capas] == ["mnt:montes_utilidad_publica", "urb:clasificacion_suelo"]
    assert capas[1].titulo == "Clasificacion del suelo (PGOU)"


def test_de_un_arcgis_guarda_el_numero_de_capa_no_solo_el_nombre():
    """La consulta va a `/MapServer/{id}/query`: sin el número no se puede pedir nada."""
    capas = capas_de_arcgis(ARCGIS)

    montes = [c for c in capas if "Montes" in c.titulo][0]
    assert montes.ref == "0"


def test_una_capa_raster_no_sirve_para_cruzar_areas():
    """Un raster no tiene geometría que intersecar: cuenta tanto como una imagen WMS.

    Meterlo en el inventario de lo descargable haría creer que esa capa recorta
    superficie, y en el análisis saldría un cruce vacío que parece «no hay afección».
    """
    refs = {c.titulo for c in capas_de_arcgis(ARCGIS)}

    assert "Ortofoto 2024" not in refs


@pytest.mark.db
def test_inventaria_y_clasifica_por_tema_lo_que_encuentra(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE capas.servicio CASCADE")
        cur.execute(
            "INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, "
            "protocolo, estado, url_vectorial, protocolo_vectorial, vectorial_estado) "
            "VALUES ('x', 'O', 'Aragón', 'montes_utilidad_publica', 'bloqueante', "
            "'https://ej.es/wms', 'WMS', 'vivo', 'https://ej.es/wfs', 'WFS', 'con_canal')"
        )
    conn.commit()

    resumen = inventariar_canales(conn, pedir=lambda url, protocolo: (200, CAPACIDADES_WFS))

    assert resumen.capas == 2
    with conn.cursor() as cur:
        cur.execute(
            "SELECT ref, temas FROM capas.capa_vectorial WHERE servicio_id='x' ORDER BY ref"
        )
        filas = cur.fetchall()
    temas = dict(filas)
    assert "montes_utilidad_publica" in temas["mnt:montes_utilidad_publica"]
    assert "planeamiento_urbanistico" in temas["urb:clasificacion_suelo"]
