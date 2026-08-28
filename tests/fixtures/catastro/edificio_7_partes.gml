<?xml version="1.0" encoding="UTF-8"?>
<!-- Extracto TRANSFORMADO a partir del Catastro (trasladado y anonimizado).
     Estructura y áreas conservadas para los tests. Origen del formato:
     https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx (GetBuildingByParcel, EPSG::25830).
     Referencia catastral: ficticia (dato transformado)
     Partes (PolygonPatch): 7 | Anillos interiores (patios): 0
     Area de la huella segun PostGIS ST_GeomFromGML sobre este mismo XML: 23097.65 m2.
     Esa cifra es la vara de medir: la calcula GEOS, no nuestro parser, asi que un fallo
     nuestro no puede esconderse detras de ella. Catastro NO publica el area de la huella
     (su officialArea es la CONSTRUIDA), por eso el contraste se hace contra la geometria. -->
<gml:FeatureCollection xmlns:ad="urn:x-inspire:specification:gmlas:Addresses:3.0" xmlns:base="urn:x-inspire:specification:gmlas:BaseTypes:3.2" xmlns:bu-base="http://inspire.jrc.ec.europa.eu/schemas/bu-base/3.0" xmlns:bu-core2d="http://inspire.jrc.ec.europa.eu/schemas/bu-core2d/2.0" xmlns:bu-ext2d="http://inspire.jrc.ec.europa.eu/schemas/bu-ext2d/2.0" xmlns:cp="urn:x-inspire:specification:gmlas:CadastralParcels:3.0" xmlns:el-bas="http://inspire.jrc.ec.europa.eu/schemas/el-bas/2.0" xmlns:el-cov="http://inspire.jrc.ec.europa.eu/schemas/el-cov/2.0" xmlns:el-tin="http://inspire.jrc.ec.europa.eu/schemas/el-tin/2.0" xmlns:el-vec="http://inspire.jrc.ec.europa.eu/schemas/el-vec/2.0" xmlns:gco="http://www.isotc211.org/2005/gco" xmlns:gmd="http://www.isotc211.org/2005/gmd" xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:gmlcov="http://www.opengis.net/gmlcov/1.0" xmlns:gn="urn:x-inspire:specification:gmlas:GeographicalNames:3.0" xmlns:gsr="http://www.isotc211.org/2005/gsr" xmlns:gss="http://www.isotc211.org/2005/gss" xmlns:gts="http://www.isotc211.org/2005/gts" xmlns:swe="http://www.opengis.net/swe/2.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <gml:featureMember>
    <bu-ext2d:Building gml:id="ES.SDGC.BU.04066A07700137">
    <gml:boundedBy>
      <gml:Envelope srsName="urn:ogc:def:crs:EPSG::25830">
         <gml:lowerCorner>574928.94 4089375.16</gml:lowerCorner>
         <gml:upperCorner>575092.96 4089678.55</gml:upperCorner>
      </gml:Envelope>
    </gml:boundedBy>
      <bu-core2d:beginLifespanVersion>2020-05-05T00:00:00</bu-core2d:beginLifespanVersion>
      <bu-core2d:conditionOfConstruction>functional</bu-core2d:conditionOfConstruction>
      <bu-core2d:dateOfConstruction>
        <bu-core2d:DateOfEvent>
          <bu-core2d:beginning>1991-01-01T00:00:00</bu-core2d:beginning>
          <bu-core2d:end>2003-01-01T00:00:00</bu-core2d:end>
        </bu-core2d:DateOfEvent>
      </bu-core2d:dateOfConstruction>
      <bu-core2d:endLifespanVersion xsi:nil="true" nilReason="other:unpopulated"></bu-core2d:endLifespanVersion>
      <bu-core2d:externalReference>
        <bu-core2d:ExternalReference>
          <bu-core2d:informationSystem><![CDATA[https://www1.sedecatastro.gob.es/CYCBienInmueble/OVCListaBienes.aspx?rc1=04066A0&rc2=7700137]]></bu-core2d:informationSystem>
          <bu-core2d:informationSystemName></bu-core2d:informationSystemName>
          <bu-core2d:reference>04066A07700137</bu-core2d:reference>
        </bu-core2d:ExternalReference>
      </bu-core2d:externalReference>
      <bu-core2d:inspireId>
        <base:Identifier>
          <base:localId>04066A07700137</base:localId>
          <base:namespace>ES.SDGC.BU</base:namespace>
        </base:Identifier>
      </bu-core2d:inspireId>
      <bu-core2d:addresses xlink:href="http://ovc.catastro.meh.es/INSPIRE/wfsAD.aspx?service=wfs&amp;version=2&amp;request=GetFeature&amp;STOREDQUERIE_ID=GetadByRefcat&amp;refcat=04066A07700137&amp;srsname=EPSG::25830"></bu-core2d:addresses>
      <bu-core2d:cadastralParcels xlink:href="http://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx?service=wfs&amp;version=2&amp;request=GetFeature&amp;STOREDQUERIE_ID=GetParcel&amp;refcat=04066A07700137&amp;srsname=EPSG::25830"></bu-core2d:cadastralParcels>
      <bu-ext2d:geometry>
       <bu-core2d:BuildingGeometry>
        <bu-core2d:geometry>
         <gml:Surface gml:id="Surface_ES.SDGC.BU.04066A07700137" srsName="urn:ogc:def:crs:EPSG::25830">
           <gml:patches>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="18">712027.63 4330626.03 712042.11 4330622.36 712038.11 4330606.59 712023.63 4330610.26 712020.26 4330596.95 712092.96 4330578.53 712074.54 4330505.83 712048.37 4330512.46 712045.91 4330502.76 712023.62 4330508.41 711992.91 4330387.24 711983.22 4330389.70 711979.54 4330375.16 711940.57 4330385.03 711962.67 4330472.27 711928.94 4330480.82 711969.47 4330640.77 712027.63 4330626.03</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">711961.12 4330678.55 711970.56 4330678.55 711970.56 4330673.76 711961.12 4330673.76 711961.12 4330678.55</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">712009.43 4330389.33 712028.81 4330467.56 712033.72 4330466.34 712014.35 4330388.12 712009.43 4330389.33</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">712038.70 4330471.63 712083.96 4330470.86 712083.96 4330465.93 712038.70 4330466.70 712038.70 4330471.63</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">712072.41 4330599.64 712047.48 4330605.95 712051.14 4330620.42 712076.07 4330614.10 712072.41 4330599.64</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">712052.42 4330625.05 712053.79 4330630.60 712065.89 4330627.62 712064.53 4330622.08 712052.42 4330625.05</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">712082.36 4330474.93 712085.77 4330494.84 712090.68 4330494.00 712087.27 4330474.09 712082.36 4330474.93</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
              </gml:patches>
            </gml:Surface>
        </bu-core2d:geometry>
 	      <bu-core2d:horizontalGeometryEstimatedAccuracy uom="m">0.1</bu-core2d:horizontalGeometryEstimatedAccuracy>
 	      <bu-core2d:horizontalGeometryReference>footPrint</bu-core2d:horizontalGeometryReference>
 	      <bu-core2d:referenceGeometry>true</bu-core2d:referenceGeometry>
       </bu-core2d:BuildingGeometry>
      </bu-ext2d:geometry>
        <bu-ext2d:currentUse>3_industrial</bu-ext2d:currentUse>
      <bu-ext2d:numberOfBuildingUnits>1</bu-ext2d:numberOfBuildingUnits>
      <bu-ext2d:numberOfDwellings>0</bu-ext2d:numberOfDwellings>
      <bu-ext2d:numberOfFloorsAboveGround xsi:nil="true" nilReason="other:unpopulated"></bu-ext2d:numberOfFloorsAboveGround>
      <bu-ext2d:document>
         <bu-ext2d:Document>
          <bu-ext2d:documentLink>http://ovc.catastro.meh.es/OVCServWeb/OVCWcfLibres/OVCFotoFachada.svc/RecuperarFotoFachadaGet?ReferenciaCatastral=04066A07700137</bu-ext2d:documentLink>
          <bu-ext2d:format>jpeg</bu-ext2d:format>
          <bu-ext2d:sourceStatus>NotOfficial</bu-ext2d:sourceStatus>
         </bu-ext2d:Document>
      </bu-ext2d:document>
      <bu-ext2d:officialArea>
         <bu-ext2d:OfficialArea>
          <bu-ext2d:officialAreaReference>grossFloorArea</bu-ext2d:officialAreaReference>
          <bu-ext2d:value uom="m2">23232</bu-ext2d:value>
         </bu-ext2d:OfficialArea>
      </bu-ext2d:officialArea>
    </bu-ext2d:Building>
  </gml:featureMember>
</gml:FeatureCollection>
