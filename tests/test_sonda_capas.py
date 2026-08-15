"""La sonda que decide si un servicio de capas entra en el catálogo.

Al catálogo no entra lo que alguien creyó, sino lo que el servidor respondió. Dos cosas
reales lo justifican:

- El catálogo heredado apuntaba a `wms.mapama.gob.es`, que sigue en pie devolviendo un
  error interno mientras las capas vivas se habían mudado a `geoserver.iepnb.es`.
- Consultar Doñana con los ejes al revés devuelve **cero afecciones sin dar error**. En
  una prefactibilidad eso es firmar que no hay afección ambiental donde sí la hay.
"""

from grid_core.capas.sonda import capas_de, estado_de_respuesta, version_de

WMS = """<?xml version="1.0"?>
<WMS_Capabilities version="1.3.0">
  <Service><Title>Red Natura 2000</Title></Service>
  <Capability><Layer>
    <Title>Grupo</Title>
    <Layer queryable="1"><Name>rn2000</Name><Title>Red Natura 2000</Title>
      <CRS>EPSG:4326</CRS><CRS>CRS:84</CRS></Layer>
    <Layer queryable="1"><Name>rn2000_2024</Name><Title>RN2000 (2024)</Title></Layer>
  </Layer></Capability>
</WMS_Capabilities>"""

WFS = """<?xml version="1.0"?>
<wfs:WFS_Capabilities version="2.0.0" xmlns:wfs="http://www.opengis.net/wfs/2.0">
  <FeatureTypeList>
    <FeatureType><Name>RN2000:rn2000</Name><Title>Red Natura 2000</Title>
      <DefaultCRS>urn:ogc:def:crs:EPSG::4326</DefaultCRS></FeatureType>
  </FeatureTypeList>
</wfs:WFS_Capabilities>"""

# Lo que devolvía el servidor viejo de MITECO a CUALQUIER petición.
ERROR_MITECO = (
    '<ServiceExceptionReport version="1.1.1"><ServiceException code="InvalidFormat">'
    "<![CDATA[ Referencia a objeto no establecida como instancia de un objeto. ]]>"
    "</ServiceException></ServiceExceptionReport>"
)


def test_lee_las_capas_de_un_wms():
    assert capas_de(WMS, "WMS") == [
        ("rn2000", "Red Natura 2000"),
        ("rn2000_2024", "RN2000 (2024)"),
    ]


def test_lee_los_tipos_de_un_wfs():
    assert capas_de(WFS, "WFS") == [("RN2000:rn2000", "Red Natura 2000")]


def test_lee_la_version_declarada():
    assert version_de(WMS) == "1.3.0"
    assert version_de(WFS) == "2.0.0"


def test_un_200_con_excepcion_dentro_no_es_un_servicio_vivo():
    """El caso que me tuvo media hora dando el servicio por bueno: HTTP 200 con el error
    metido en el cuerpo."""
    estado, detalle = estado_de_respuesta(200, ERROR_MITECO, "WMS")

    assert estado == "error"
    assert "excepción" in detalle.lower()


def test_un_200_sin_capas_tampoco_vale():
    estado, detalle = estado_de_respuesta(200, "<WMS_Capabilities/>", "WMS")

    assert estado == "sin_capas"


def test_un_servicio_con_capas_esta_vivo():
    estado, _ = estado_de_respuesta(200, WMS, "WMS")

    assert estado == "vivo"


def test_un_error_http_se_registra_como_tal():
    estado, detalle = estado_de_respuesta(503, "", "WMS")

    assert estado == "error"
    assert "503" in detalle


# Los servidores ArcGIS envuelven nombre y título en CDATA, y además nombran sus capas
# con números: el significado vive ENTERO en el título. Perderlo dejaba media España
# con capas llamadas "1", "2", "5" e imposibles de clasificar.
WMS_ARCGIS = """<?xml version="1.0"?>
<WMS_Capabilities version="1.3.0">
  <Capability><Layer>
    <Title><![CDATA[Riesgos de Cantabria]]></Title>
    <Layer queryable="1">
      <Name><![CDATA[13]]></Name>
      <Title><![CDATA[Zonas Inundables SNCZI T=100 años]]></Title>
    </Layer>
    <Layer queryable="1">
      <Name>14</Name>
      <Title><![CDATA[ARPSIs]]></Title>
    </Layer>
  </Layer></Capability>
</WMS_Capabilities>"""


def test_lee_los_titulos_envueltos_en_cdata():
    assert capas_de(WMS_ARCGIS, "WMS") == [
        ("13", "Zonas Inundables SNCZI T=100 años"),
        ("14", "ARPSIs"),
    ]


def test_un_servicio_arcgis_cuenta_como_vivo():
    estado, _ = estado_de_respuesta(200, WMS_ARCGIS, "WMS")

    assert estado == "vivo"
