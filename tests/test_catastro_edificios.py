"""Edificios de Catastro: la capa que desbloquea la superficie implantable.

Es el dato que faltaba para que el motor discrimine de verdad. Y de paso resuelve dos
capas de una sola descarga: agrupando las huellas industriales salen los polígonos, y el
área de esas mismas huellas es la cubierta aprovechable.

El error que hay que evitar a toda costa está en el área. Catastro publica `officialArea`,
que es la superficie CONSTRUIDA TOTAL de todo el edificio: en una nave de dos plantas es el
doble de lo que ve el sol. La cubierta es el área del POLÍGONO. Confundirlas duplicaría la
potencia instalable de media España.
"""

import pytest

from grid_core.catastro.edificio import (
    Edificio, area_de_cubierta_m2, leer_edificios_gml, solo_industriales,
)

# ESTA es la forma real del GML de Catastro, copiada de una descarga verdadera. La primera
# versión de este fixture estaba INVENTADA y por eso los tests pasaban en verde mientras el
# parser fallaba contra el fichero de verdad: buscaba «OfficialAreaValue» donde Catastro
# escribe «OfficialArea», y el sistema de coordenadas en un MultiSurface que no existe.
# Un fixture inventado no prueba nada: prueba que el código coincide con la imaginación.
GML = """<?xml version="1.0" encoding="UTF-8"?>
<gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml/3.2"
    xmlns:bu-ext2d="http://inspire.jrc.ec.europa.eu/schemas/bu-ext2d/2.0">
  <gml:featureMember>
    <bu-ext2d:Building gml:id="ES.SDGC.BU.0001">
      <bu-ext2d:currentUse>3_industrial</bu-ext2d:currentUse>
      <bu-ext2d:numberOfBuildingUnits>1</bu-ext2d:numberOfBuildingUnits>
      <bu-ext2d:officialArea>
        <bu-ext2d:OfficialArea>
          <bu-ext2d:officialAreaReference>grossFloorArea</bu-ext2d:officialAreaReference>
          <bu-ext2d:value uom="m2">2000</bu-ext2d:value>
        </bu-ext2d:OfficialArea>
      </bu-ext2d:officialArea>
      <bu-ext2d:geometry>
        <gml:Surface gml:id="Surface_1" srsName="urn:ogc:def:crs:EPSG::25830">
          <gml:patches><gml:PolygonPatch><gml:exterior><gml:LinearRing>
            <gml:posList srsDimension="2" count="5">0 0 100 0 100 100 0 100 0 0</gml:posList>
          </gml:LinearRing></gml:exterior></gml:PolygonPatch></gml:patches>
        </gml:Surface>
      </bu-ext2d:geometry>
    </bu-ext2d:Building>
  </gml:featureMember>
  <gml:featureMember>
    <bu-ext2d:Building gml:id="ES.SDGC.BU.0002">
      <bu-ext2d:currentUse>1_residential</bu-ext2d:currentUse>
      <bu-ext2d:geometry>
        <gml:Surface gml:id="Surface_2" srsName="urn:ogc:def:crs:EPSG::25830">
          <gml:patches><gml:PolygonPatch><gml:exterior><gml:LinearRing>
            <gml:posList srsDimension="2" count="5">0 0 10 0 10 10 0 10 0 0</gml:posList>
          </gml:LinearRing></gml:exterior></gml:PolygonPatch></gml:patches>
        </gml:Surface>
      </bu-ext2d:geometry>
    </bu-ext2d:Building>
  </gml:featureMember>
  <gml:featureMember>
    <bu-ext2d:Building gml:id="ES.SDGC.BU.0003">
      <bu-ext2d:currentUse>3_industrial</bu-ext2d:currentUse>
      <bu-ext2d:geometry>
        <gml:MultiSurface srsName="urn:ogc:def:crs:EPSG::25830">
          <gml:surfaceMember><gml:Surface><gml:patches><gml:PolygonPatch><gml:exterior><gml:LinearRing>
            <gml:posList srsDimension="2" count="5">0 0 60 0 60 60 0 60 0 0</gml:posList>
          </gml:LinearRing></gml:exterior></gml:PolygonPatch></gml:patches></gml:Surface></gml:surfaceMember>
          <gml:surfaceMember><gml:Surface><gml:patches><gml:PolygonPatch><gml:exterior><gml:LinearRing>
            <gml:posList srsDimension="2" count="5">100 100 120 100 120 120 100 120 100 100</gml:posList>
          </gml:LinearRing></gml:exterior></gml:PolygonPatch></gml:patches></gml:Surface></gml:surfaceMember>
        </gml:MultiSurface>
      </bu-ext2d:geometry>
    </bu-ext2d:Building>
  </gml:featureMember>
</gml:FeatureCollection>
"""


# ---------------------------------------------------------------------------
# Leer lo que publica Catastro
# ---------------------------------------------------------------------------

def test_lee_los_edificios_del_gml():
    edificios = leer_edificios_gml(GML)

    assert len(edificios) == 3


def test_conserva_el_uso_de_cada_edificio():
    usos = {e.uso for e in leer_edificios_gml(GML)}

    assert usos == {"3_industrial", "1_residential"}


def test_conserva_la_referencia_del_edificio():
    """Sin identificador no se puede volver a la fuente ni detectar duplicados."""
    for e in leer_edificios_gml(GML):
        assert e.referencia


def test_se_pueden_pedir_solo_los_industriales():
    """Es el filtro que da a la vez los polígonos y la cubierta aprovechable."""
    industriales = solo_industriales(leer_edificios_gml(GML))

    assert len(industriales) == 2
    assert industriales[0].uso == "3_industrial"


def test_un_gml_vacio_devuelve_lista_vacia_sin_reventar():
    """Un municipio sin edificios de ese tipo no es un error."""
    vacio = '<?xml version="1.0"?><gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml/3.2"/>'

    assert leer_edificios_gml(vacio) == []


# ---------------------------------------------------------------------------
# El área: donde está el error que duplicaría media España
# ---------------------------------------------------------------------------

def test_la_cubierta_es_el_area_del_poligono():
    """100 x 100 metros son 10.000 m² de cubierta, los que ve el sol."""
    industrial = solo_industriales(leer_edificios_gml(GML))[0]

    assert area_de_cubierta_m2(industrial) == pytest.approx(10_000, rel=0.01)


def test_la_superficie_construida_es_otra_cosa_y_se_guarda_aparte():
    """Catastro dice 2.000 m² construidos en una huella de 10.000: son magnitudes distintas."""
    industrial = solo_industriales(leer_edificios_gml(GML))[0]

    assert industrial.superficie_construida_m2 == 2000
    assert area_de_cubierta_m2(industrial) != industrial.superficie_construida_m2


def test_un_edificio_sin_superficie_construida_no_inventa_un_cero():
    """None y 0 dicen cosas distintas: uno es «no lo publica» y el otro «no tiene»."""
    residencial = [e for e in leer_edificios_gml(GML) if e.uso == "1_residential"][0]

    assert residencial.superficie_construida_m2 is None


def test_la_cubierta_se_calcula_igual_aunque_falte_la_superficie_construida():
    """El área del polígono no depende de lo que Catastro publique o deje de publicar."""
    residencial = [e for e in leer_edificios_gml(GML) if e.uso == "1_residential"][0]

    assert area_de_cubierta_m2(residencial) == pytest.approx(100, rel=0.01)


def test_se_conserva_el_sistema_de_coordenadas():
    """Calcular el área en grados en vez de metros daría un número sin sentido."""
    industrial = solo_industriales(leer_edificios_gml(GML))[0]

    assert "25830" in industrial.srs


def test_las_plantas_estimadas_salen_de_dividir_construida_entre_huella():
    """Catastro no publica el número de plantas: viene siempre vacío."""
    from grid_core.catastro.edificio import plantas_estimadas

    industrial = solo_industriales(leer_edificios_gml(GML))[0]

    # 2.000 construidos sobre 10.000 de huella: menos de una planta completa.
    assert plantas_estimadas(industrial) == pytest.approx(0.2, rel=0.01)


def test_sin_superficie_construida_no_se_estiman_plantas():
    """Devolver 1 por defecto sería inventar. Se dice que no se sabe."""
    from grid_core.catastro.edificio import plantas_estimadas

    residencial = [e for e in leer_edificios_gml(GML) if e.uso == "1_residential"][0]

    assert plantas_estimadas(residencial) is None


def test_un_edificio_de_varias_partes_suma_todas_su_cubierta():
    """LA FÓRMULA CORRECTA, ya implementada y contrastada contra el Catastro oficial.

    Un edificio de Catastro puede venir en VARIAS partes (varios surfaceMember): una nave
    de 60x60 y un anexo de 20x20 son 3.600 + 400 = 4.000 m² de cubierta. El parser actual
    (`_contorno`, edificio.py:84) hace `next()` sobre el primer posList y tira el resto,
    así que devuelve solo 3.600. Medido en producción: hasta un 50% de superficie perdida
    en un edificio real, y afecta a las 1.016.399 filas por diseño (st_nrings=1 en todas).

    Este test es su definición sobre un GML mínimo; los que cierran esta sección lo
    contrastan contra parcelas reales descargadas del WFS oficial, que es la prueba de
    que la fórmula MIDE bien y no solo de que el código hace lo que el test dice.
    """
    multi = [e for e in leer_edificios_gml(GML) if e.referencia == "ES.SDGC.BU.0003"][0]
    assert area_de_cubierta_m2(multi) == pytest.approx(4000, rel=0.01)


# ---------------------------------------------------------------------------
# La fórmula correcta, contrastada contra parcelas REALES del Catastro
# ---------------------------------------------------------------------------
# Las fixtures de esta sección son extractos de descargas verdaderas del WFS INSPIRE
# (GetBuildingByParcel, 20-ago-2026). El área contra la que se contrastan NO la calcula
# este código: la calcula PostGIS/GEOS (ST_GeomFromGML) sobre el mismo XML oficial. Es
# deliberado — una vara de medir hecha con el propio parser mediría su propio error.
#
# Y un aviso sobre el «área oficial»: Catastro NO publica el área de la huella. Lo que
# publica (officialArea) es la superficie CONSTRUIDA, que en una nave de dos plantas es el
# doble. Contrastar la cubierta contra ella sería comparar dos magnitudes distintas.

import pathlib

FIXTURES = pathlib.Path(__file__).parent / "fixtures" / "catastro"


def _real(nombre):
    return leer_edificios_gml((FIXTURES / nombre).read_text(encoding="utf-8"))[0]


def test_una_parcela_real_de_una_sola_parte_ya_medida_no_cambia():
    """Control: el caso simple, que hoy ya sale bien, tiene que seguir saliendo bien."""
    assert area_de_cubierta_m2(_real("edificio_1_parte.gml")) == pytest.approx(2584.71, rel=0.001)


def test_una_parcela_real_de_tres_partes_suma_las_tres():
    """4966620XH8246N: tres cuerpos disjuntos. El parser viejo devolvía solo el primero."""
    assert area_de_cubierta_m2(_real("edificio_3_partes.gml")) == pytest.approx(8545.51, rel=0.001)


def test_una_parcela_real_de_siete_partes_suma_las_siete():
    """04066A07700137: siete partes. Medido contra la BD actual, se perdía un 5,3%."""
    assert area_de_cubierta_m2(_real("edificio_7_partes.gml")) == pytest.approx(23097.65, rel=0.001)


def test_una_parcela_real_de_cuarenta_y_dos_partes_las_suma_todas():
    """6293101YH4669S: el caso extremo de la muestra. La BD actual pierde aquí un 30%."""
    assert area_de_cubierta_m2(_real("edificio_42_partes.gml")) == pytest.approx(31251.10, rel=0.001)


def test_los_patios_interiores_se_restan_no_se_suman():
    """8718213YH0481H: un edificio con OCHO patios de luces.

    Un `interior` es un hueco: por él no entra sol ni se pone un panel. Sumarlo como si
    fuera una parte más INVENTA superficie. La BD actual da aquí un 6,9% de más, que es el
    mismo error del multi-parte pero en la dirección contraria y por eso pasaba inadvertido.
    """
    assert area_de_cubierta_m2(_real("edificio_8_patios.gml")) == pytest.approx(9905.95, rel=0.001)


def test_el_contorno_conserva_todas_las_partes_y_sus_huecos():
    """La geometría se guarda entera, no solo su área: PostGIS necesita el multipolígono."""
    tres = _real("edificio_3_partes.gml")
    con_patios = _real("edificio_8_patios.gml")

    assert len(tres.contorno) == 3
    assert all(len(parte.interiores) == 0 for parte in tres.contorno)
    assert len(con_patios.contorno) == 1
    assert len(con_patios.contorno[0].interiores) == 8
