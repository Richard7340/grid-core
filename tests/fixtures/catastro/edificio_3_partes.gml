<?xml version="1.0" encoding="UTF-8"?>
<!-- Extracto TRANSFORMADO a partir del Catastro (trasladado y anonimizado).
     Estructura y áreas conservadas para los tests. Origen del formato:
     https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx (GetBuildingByParcel, EPSG::25830).
     Referencia catastral: ficticia (dato transformado)
     Partes (PolygonPatch): 3 | Anillos interiores (patios): 0
     Area de la huella segun PostGIS ST_GeomFromGML sobre este mismo XML: 8545.51 m2.
     Esa cifra es la vara de medir: la calcula GEOS, no nuestro parser, asi que un fallo
     nuestro no puede esconderse detras de ella. Catastro NO publica el area de la huella
     (su officialArea es la CONSTRUIDA), por eso el contraste se hace contra la geometria. -->
<gml:FeatureCollection xmlns:ad="urn:x-inspire:specification:gmlas:Addresses:3.0" xmlns:base="urn:x-inspire:specification:gmlas:BaseTypes:3.2" xmlns:bu-base="http://inspire.jrc.ec.europa.eu/schemas/bu-base/3.0" xmlns:bu-core2d="http://inspire.jrc.ec.europa.eu/schemas/bu-core2d/2.0" xmlns:bu-ext2d="http://inspire.jrc.ec.europa.eu/schemas/bu-ext2d/2.0" xmlns:cp="urn:x-inspire:specification:gmlas:CadastralParcels:3.0" xmlns:el-bas="http://inspire.jrc.ec.europa.eu/schemas/el-bas/2.0" xmlns:el-cov="http://inspire.jrc.ec.europa.eu/schemas/el-cov/2.0" xmlns:el-tin="http://inspire.jrc.ec.europa.eu/schemas/el-tin/2.0" xmlns:el-vec="http://inspire.jrc.ec.europa.eu/schemas/el-vec/2.0" xmlns:gco="http://www.isotc211.org/2005/gco" xmlns:gmd="http://www.isotc211.org/2005/gmd" xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:gmlcov="http://www.opengis.net/gmlcov/1.0" xmlns:gn="urn:x-inspire:specification:gmlas:GeographicalNames:3.0" xmlns:gsr="http://www.isotc211.org/2005/gsr" xmlns:gss="http://www.isotc211.org/2005/gss" xmlns:gts="http://www.isotc211.org/2005/gts" xmlns:swe="http://www.opengis.net/swe/2.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <gml:featureMember>
    <bu-ext2d:Building gml:id="ES.SDGC.BU.FICTICIA0001">
    <gml:boundedBy>
      <gml:Envelope srsName="urn:ogc:def:crs:EPSG::25830">
         <gml:lowerCorner>684790.37 4226370.41</gml:lowerCorner>
         <gml:upperCorner>684954.96 4226524.18</gml:upperCorner>
      </gml:Envelope>
    </gml:boundedBy>
      <bu-core2d:beginLifespanVersion>2020-05-28T00:00:00</bu-core2d:beginLifespanVersion>
      <bu-core2d:conditionOfConstruction>functional</bu-core2d:conditionOfConstruction>
      <bu-core2d:dateOfConstruction>
        <bu-core2d:DateOfEvent>
          <bu-core2d:beginning>2009-01-01T00:00:00</bu-core2d:beginning>
          <bu-core2d:end>2019-01-01T00:00:00</bu-core2d:end>
        </bu-core2d:DateOfEvent>
      </bu-core2d:dateOfConstruction>
      <bu-core2d:endLifespanVersion xsi:nil="true" nilReason="other:unpopulated"></bu-core2d:endLifespanVersion>
      <bu-core2d:externalReference>
        <bu-core2d:ExternalReference>
          <bu-core2d:informationSystem><![CDATA[https://www1.sedecatastro.gob.es/CYCBienInmueble/OVCListaBienes.aspx?rc1=4966620&rc2=XH8246N]]></bu-core2d:informationSystem>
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
                      <gml:posList srsDimension="2" count="43">821796.63 4467494.48 821798.08 4467496.46 821798.90 4467497.85 821800.16 4467500.14 821802.04 4467502.95 821807.61 4467507.56 821809.54 4467505.26 821810.74 4467506.26 821814.28 4467505.85 821814.62 4467509.80 821818.50 4467509.42 821818.81 4467513.30 821822.73 4467513.00 821823.03 4467516.60 821825.13 4467518.41 821828.43 4467514.49 821839.70 4467524.18 821865.82 4467493.20 821855.17 4467482.72 821861.11 4467475.66 821861.20 4467475.74 821888.99 4467442.71 821893.77 4467446.74 821923.00 4467412.03 821924.90 4467413.63 821931.87 4467405.34 821925.08 4467399.62 821907.48 4467384.82 821903.80 4467385.10 821903.46 4467381.24 821899.58 4467381.53 821899.33 4467377.96 821890.35 4467370.41 821845.38 4467423.87 821842.75 4467421.71 821836.96 4467428.61 821839.59 4467430.75 821829.18 4467443.12 821823.47 4467438.22 821794.27 4467472.98 821800.11 4467477.68 821790.37 4467489.24 821796.63 4467494.48</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">821938.39 4467407.58 821942.47 4467411.30 821949.46 4467403.64 821945.38 4467399.92 821938.39 4467407.58</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="32">821954.67 4467397.86 821954.91 4467396.92 821954.96 4467395.96 821954.82 4467395.00 821954.47 4467394.09 821953.95 4467393.28 821953.27 4467392.59 821952.47 4467392.05 821951.57 4467391.69 821950.62 4467391.52 821949.65 4467391.55 821948.71 4467391.78 821947.84 4467392.20 821947.07 4467392.79 821946.82 4467393.04 821946.25 4467393.82 821945.84 4467394.70 821945.63 4467395.64 821945.62 4467396.61 821945.80 4467397.56 821946.18 4467398.45 821946.73 4467399.25 821947.43 4467399.91 821948.26 4467400.42 821949.17 4467400.75 821950.13 4467400.88 821951.09 4467400.81 821952.02 4467400.55 821952.88 4467400.10 821953.63 4467399.48 821954.23 4467398.72 821954.67 4467397.86</gml:posList>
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
          <bu-ext2d:documentLink>http://ovc.catastro.meh.es/OVCServWeb/OVCWcfLibres/OVCFotoFachada.svc/RecuperarFotoFachadaGet?ReferenciaCatastral=FICTICIA0001</bu-ext2d:documentLink>
          <bu-ext2d:format>jpeg</bu-ext2d:format>
          <bu-ext2d:sourceStatus>NotOfficial</bu-ext2d:sourceStatus>
         </bu-ext2d:Document>
      </bu-ext2d:document>
      <bu-ext2d:officialArea>
         <bu-ext2d:OfficialArea>
          <bu-ext2d:officialAreaReference>grossFloorArea</bu-ext2d:officialAreaReference>
          <bu-ext2d:value uom="m2">9751</bu-ext2d:value>
         </bu-ext2d:OfficialArea>
      </bu-ext2d:officialArea>
    </bu-ext2d:Building>
  </gml:featureMember>
</gml:FeatureCollection>
