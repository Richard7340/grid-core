<?xml version="1.0" encoding="UTF-8"?>
<!-- Extracto TRANSFORMADO a partir del Catastro (trasladado y anonimizado).
     Estructura y áreas conservadas para los tests. Origen del formato:
     https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx (GetBuildingByParcel, EPSG::25830).
     Referencia catastral: ficticia (dato transformado)
     Partes (PolygonPatch): 1 | Anillos interiores (patios): 8
     Area de la huella segun PostGIS ST_GeomFromGML sobre este mismo XML: 9905.95 m2.
     Esa cifra es la vara de medir: la calcula GEOS, no nuestro parser, asi que un fallo
     nuestro no puede esconderse detras de ella. Catastro NO publica el area de la huella
     (su officialArea es la CONSTRUIDA), por eso el contraste se hace contra la geometria. -->
<gml:FeatureCollection xmlns:ad="urn:x-inspire:specification:gmlas:Addresses:3.0" xmlns:base="urn:x-inspire:specification:gmlas:BaseTypes:3.2" xmlns:bu-base="http://inspire.jrc.ec.europa.eu/schemas/bu-base/3.0" xmlns:bu-core2d="http://inspire.jrc.ec.europa.eu/schemas/bu-core2d/2.0" xmlns:bu-ext2d="http://inspire.jrc.ec.europa.eu/schemas/bu-ext2d/2.0" xmlns:cp="urn:x-inspire:specification:gmlas:CadastralParcels:3.0" xmlns:el-bas="http://inspire.jrc.ec.europa.eu/schemas/el-bas/2.0" xmlns:el-cov="http://inspire.jrc.ec.europa.eu/schemas/el-cov/2.0" xmlns:el-tin="http://inspire.jrc.ec.europa.eu/schemas/el-tin/2.0" xmlns:el-vec="http://inspire.jrc.ec.europa.eu/schemas/el-vec/2.0" xmlns:gco="http://www.isotc211.org/2005/gco" xmlns:gmd="http://www.isotc211.org/2005/gmd" xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:gmlcov="http://www.opengis.net/gmlcov/1.0" xmlns:gn="urn:x-inspire:specification:gmlas:GeographicalNames:3.0" xmlns:gsr="http://www.isotc211.org/2005/gsr" xmlns:gss="http://www.isotc211.org/2005/gss" xmlns:gts="http://www.isotc211.org/2005/gts" xmlns:swe="http://www.opengis.net/swe/2.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <gml:featureMember>
    <bu-ext2d:Building gml:id="ES.SDGC.BU.FICTICIA0001">
    <gml:boundedBy>
      <gml:Envelope srsName="urn:ogc:def:crs:EPSG::25830">
         <gml:lowerCorner>708517.37 4241563.88</gml:lowerCorner>
         <gml:upperCorner>708652.75 4241738.31</gml:upperCorner>
      </gml:Envelope>
    </gml:boundedBy>
      <bu-core2d:beginLifespanVersion>2022-06-15T00:00:00</bu-core2d:beginLifespanVersion>
      <bu-core2d:conditionOfConstruction>functional</bu-core2d:conditionOfConstruction>
      <bu-core2d:dateOfConstruction>
        <bu-core2d:DateOfEvent>
          <bu-core2d:beginning>2007-01-01T00:00:00</bu-core2d:beginning>
          <bu-core2d:end>2007-01-01T00:00:00</bu-core2d:end>
        </bu-core2d:DateOfEvent>
      </bu-core2d:dateOfConstruction>
      <bu-core2d:endLifespanVersion xsi:nil="true" nilReason="other:unpopulated"></bu-core2d:endLifespanVersion>
      <bu-core2d:externalReference>
        <bu-core2d:ExternalReference>
          <bu-core2d:informationSystem><![CDATA[https://www1.sedecatastro.gob.es/CYCBienInmueble/OVCListaBienes.aspx?rc1=8718213&rc2=YH0481H]]></bu-core2d:informationSystem>
          <bu-core2d:informationSystemName></bu-core2d:informationSystemName>
          <bu-core2d:reference>FICTICIA0001</bu-core2d:reference>
        </bu-core2d:ExternalReference>
      </bu-core2d:externalReference>
      <bu-core2d:inspireId>
        <base:Identifier>
          <base:localId>FICTICIA0001</base:localId>
          <base:namespace>ES.SDGC.BU</base:namespace>
        </base:Identifier>
      </bu-core2d:inspireId>
      <bu-core2d:addresses xlink:href="http://ovc.catastro.meh.es/INSPIRE/wfsAD.aspx?service=wfs&amp;version=2&amp;request=GetFeature&amp;STOREDQUERIE_ID=GetadByRefcat&amp;refcat=FICTICIA0001&amp;srsname=EPSG::25830"></bu-core2d:addresses>
      <bu-core2d:cadastralParcels xlink:href="http://ovc.catastro.meh.es/INSPIRE/wfsCP.aspx?service=wfs&amp;version=2&amp;request=GetFeature&amp;STOREDQUERIE_ID=GetParcel&amp;refcat=FICTICIA0001&amp;srsname=EPSG::25830"></bu-core2d:cadastralParcels>
      <bu-ext2d:geometry>
       <bu-core2d:BuildingGeometry>
        <bu-core2d:geometry>
         <gml:Surface gml:id="Surface_ES.SDGC.BU.FICTICIA0001" srsName="urn:ogc:def:crs:EPSG::25830">
           <gml:patches>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="38">845605.98 4482564.30 845604.57 4482563.96 845602.15 4482563.88 845600.91 4482564.05 845599.69 4482564.36 845598.52 4482564.81 845597.41 4482565.39 845596.38 4482566.10 845595.43 4482566.92 845594.59 4482567.85 845593.86 4482568.87 845568.99 4482612.12 845541.03 4482660.98 845518.27 4482701.16 845517.76 4482702.64 845517.46 4482704.18 845517.37 4482705.74 845517.50 4482707.30 845517.84 4482708.82 845518.40 4482710.29 845519.15 4482711.66 845520.08 4482712.91 845521.18 4482714.03 845521.28 4482714.09 845522.53 4482715.04 845568.42 4482738.31 845588.17 4482703.78 845594.99 4482691.87 845595.62 4482690.76 845603.07 4482677.74 845610.52 4482664.71 845617.97 4482651.69 845622.95 4482643.00 845625.42 4482638.66 845632.87 4482625.64 845640.32 4482612.62 845652.75 4482590.90 845605.98 4482564.30</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="11">845538.53 4482675.67 845551.55 4482683.12 845550.80 4482684.42 845537.79 4482676.97 845525.37 4482698.66 845538.39 4482706.11 845537.64 4482707.41 845524.63 4482699.96 845522.28 4482698.62 845536.18 4482674.32 845538.53 4482675.67</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="10">845566.72 4482727.92 845538.21 4482713.39 845538.96 4482712.09 845559.25 4482676.63 845587.53 4482692.80 845586.79 4482694.10 845559.80 4482678.67 845540.30 4482712.78 845567.49 4482726.64 845566.72 4482727.92</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">845566.72 4482727.92 845569.69 4482729.43 845566.74 4482734.59 845563.79 4482733.09 845566.72 4482727.92</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">845614.72 4482645.28 845587.74 4482629.84 845565.77 4482668.26 845592.75 4482683.68 845592.00 4482684.99 845563.72 4482668.82 845587.18 4482627.80 845615.47 4482643.97 845614.72 4482645.28</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="7">845569.70 4482727.83 845588.44 4482695.05 845589.13 4482695.44 845570.37 4482728.23 845570.33 4482728.31 845569.65 4482727.91 845569.70 4482727.83</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="12">845634.16 4482615.15 845632.67 4482614.30 845605.78 4482598.92 845605.52 4482598.78 845593.70 4482619.42 845620.68 4482634.86 845619.94 4482636.16 845591.66 4482619.98 845605.03 4482596.62 845606.59 4482597.51 845634.98 4482613.76 845634.16 4482615.15</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">845634.16 4482615.15 845634.81 4482615.52 845623.00 4482636.19 845622.34 4482635.81 845634.16 4482615.15</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                <gml:interior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">845595.08 4482685.02 845594.40 4482684.63 845616.38 4482646.23 845617.04 4482646.61 845595.08 4482685.02</gml:posList>
                    </gml:LinearRing>
                </gml:interior>
                </gml:PolygonPatch>
              </gml:patches>
            </gml:Surface>
        </bu-core2d:geometry>
 	      <bu-core2d:horizontalGeometryEstimatedAccuracy uom="m">0.1</bu-core2d:horizontalGeometryEstimatedAccuracy>
 	      <bu-core2d:horizontalGeometryReference>footPrint</bu-core2d:horizontalGeometryReference>
 	      <bu-core2d:referenceGeometry>true</bu-core2d:referenceGeometry>
       </bu-core2d:BuildingGeometry>
      </bu-ext2d:geometry>
        <bu-ext2d:currentUse>1_residential</bu-ext2d:currentUse>
      <bu-ext2d:numberOfBuildingUnits>49</bu-ext2d:numberOfBuildingUnits>
      <bu-ext2d:numberOfDwellings>0</bu-ext2d:numberOfDwellings>
      <bu-ext2d:numberOfFloorsAboveGround xsi:nil="true" nilReason="other:unpopulated"></bu-ext2d:numberOfFloorsAboveGround>
      <bu-ext2d:document>
         <bu-ext2d:Document>
          <bu-ext2d:documentLink>http://ovc.catastro.meh.es/OVCServWeb/OVCWcfLibres/OVCFotoFachada.svc/RecuperarFotoFachadaGet?ReferenciaCatastral=FICTICIA0001</bu-ext2d:documentLink>
          <bu-ext2d:format>jpeg</bu-ext2d:format>
          <bu-ext2d:sourceStatus>NotOfficial</bu-ext2d:sourceStatus>
         </bu-ext2d:Document>
      </bu-ext2d:document>
      <bu-ext2d:officialArea>
         <bu-ext2d:OfficialArea>
          <bu-ext2d:officialAreaReference>grossFloorArea</bu-ext2d:officialAreaReference>
          <bu-ext2d:value uom="m2">36390</bu-ext2d:value>
         </bu-ext2d:OfficialArea>
      </bu-ext2d:officialArea>
    </bu-ext2d:Building>
  </gml:featureMember>
</gml:FeatureCollection>
