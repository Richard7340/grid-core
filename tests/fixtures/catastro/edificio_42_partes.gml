<?xml version="1.0" encoding="UTF-8"?>
<!-- Extracto TRANSFORMADO a partir del Catastro (trasladado y anonimizado).
     Estructura y áreas conservadas para los tests. Origen del formato:
     https://ovc.catastro.meh.es/INSPIRE/wfsBU.aspx (GetBuildingByParcel, EPSG::25830).
     Referencia catastral: ficticia (dato transformado)
     Partes (PolygonPatch): 42 | Anillos interiores (patios): 0
     Area de la huella segun PostGIS ST_GeomFromGML sobre este mismo XML: 31251.1 m2.
     Esa cifra es la vara de medir: la calcula GEOS, no nuestro parser, asi que un fallo
     nuestro no puede esconderse detras de ella. Catastro NO publica el area de la huella
     (su officialArea es la CONSTRUIDA), por eso el contraste se hace contra la geometria. -->
<gml:FeatureCollection xmlns:ad="urn:x-inspire:specification:gmlas:Addresses:3.0" xmlns:base="urn:x-inspire:specification:gmlas:BaseTypes:3.2" xmlns:bu-base="http://inspire.jrc.ec.europa.eu/schemas/bu-base/3.0" xmlns:bu-core2d="http://inspire.jrc.ec.europa.eu/schemas/bu-core2d/2.0" xmlns:bu-ext2d="http://inspire.jrc.ec.europa.eu/schemas/bu-ext2d/2.0" xmlns:cp="urn:x-inspire:specification:gmlas:CadastralParcels:3.0" xmlns:el-bas="http://inspire.jrc.ec.europa.eu/schemas/el-bas/2.0" xmlns:el-cov="http://inspire.jrc.ec.europa.eu/schemas/el-cov/2.0" xmlns:el-tin="http://inspire.jrc.ec.europa.eu/schemas/el-tin/2.0" xmlns:el-vec="http://inspire.jrc.ec.europa.eu/schemas/el-vec/2.0" xmlns:gco="http://www.isotc211.org/2005/gco" xmlns:gmd="http://www.isotc211.org/2005/gmd" xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:gmlcov="http://www.opengis.net/gmlcov/1.0" xmlns:gn="urn:x-inspire:specification:gmlas:GeographicalNames:3.0" xmlns:gsr="http://www.isotc211.org/2005/gsr" xmlns:gss="http://www.isotc211.org/2005/gss" xmlns:gts="http://www.isotc211.org/2005/gts" xmlns:swe="http://www.opengis.net/swe/2.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <gml:featureMember>
    <bu-ext2d:Building gml:id="ES.SDGC.BU.FICTICIA0001">
    <gml:boundedBy>
      <gml:Envelope srsName="urn:ogc:def:crs:EPSG::25830">
         <gml:lowerCorner>746016.75 4268997.6</gml:lowerCorner>
         <gml:upperCorner>746329.05 4269239.16</gml:upperCorner>
      </gml:Envelope>
    </gml:boundedBy>
      <bu-core2d:beginLifespanVersion>2021-12-21T00:00:00</bu-core2d:beginLifespanVersion>
      <bu-core2d:conditionOfConstruction>functional</bu-core2d:conditionOfConstruction>
      <bu-core2d:dateOfConstruction>
        <bu-core2d:DateOfEvent>
          <bu-core2d:beginning>1989-01-01T00:00:00</bu-core2d:beginning>
          <bu-core2d:end>2008-01-01T00:00:00</bu-core2d:end>
        </bu-core2d:DateOfEvent>
      </bu-core2d:dateOfConstruction>
      <bu-core2d:endLifespanVersion xsi:nil="true" nilReason="other:unpopulated"></bu-core2d:endLifespanVersion>
      <bu-core2d:externalReference>
        <bu-core2d:ExternalReference>
          <bu-core2d:informationSystem><![CDATA[https://www1.sedecatastro.gob.es/CYCBienInmueble/OVCListaBienes.aspx?rc1=6293101&rc2=YH4669S]]></bu-core2d:informationSystem>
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
                      <gml:posList srsDimension="2" count="46">883208.62 4510174.76 883209.09 4510174.29 883212.81 4510178.01 883214.02 4510177.38 883214.84 4510176.92 883216.04 4510176.17 883216.82 4510175.64 883217.58 4510175.08 883218.68 4510174.19 883219.39 4510173.57 883220.41 4510172.59 883221.38 4510171.57 883222.00 4510170.86 883223.16 4510169.37 883223.71 4510168.60 883224.47 4510167.41 883224.95 4510166.60 883225.57 4510165.43 883221.71 4510161.60 883231.91 4510151.34 883214.55 4510134.07 883204.36 4510144.32 883204.24 4510144.44 883187.44 4510127.73 883186.85 4510128.33 883178.58 4510120.11 883179.17 4510119.51 883145.03 4510085.54 883144.43 4510086.14 883136.15 4510077.90 883136.74 4510077.30 883116.01 4510056.67 883102.32 4510070.43 883105.97 4510074.06 883016.75 4510163.76 883067.66 4510214.39 883070.14 4510211.90 883073.20 4510214.96 883077.21 4510210.93 883103.67 4510237.25 883136.45 4510239.16 883169.32 4510238.19 883210.31 4510196.98 883207.73 4510194.41 883218.00 4510184.08 883208.62 4510174.76</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="8">883103.86 4510048.69 883110.46 4510041.89 883124.73 4510027.42 883118.48 4510021.38 883099.08 4510040.92 883102.01 4510043.84 883100.48 4510045.41 883103.86 4510048.69</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="10">883121.10 4510018.96 883127.32 4510025.12 883145.13 4510007.71 883152.86 4510001.31 883149.69 4509997.60 883149.15 4509997.84 883142.09 4510004.41 883139.83 4510001.96 883135.19 4510004.77 883121.10 4510018.96</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883137.62 4510041.19 883128.54 4510050.32 883135.06 4510056.81 883144.11 4510047.72 883137.62 4510041.19</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883136.55 4510034.28 883137.85 4510034.41 883165.67 4510006.73 883165.31 4510005.26 883160.49 4510000.39 883158.49 4510000.05 883131.12 4510027.67 883131.58 4510029.25 883136.55 4510034.28</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883153.62 4510057.91 883146.47 4510050.80 883137.52 4510059.80 883144.67 4510066.90 883153.62 4510057.91</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883170.47 4510010.42 883168.47 4510010.08 883141.12 4510037.69 883141.57 4510039.29 883146.53 4510044.31 883147.84 4510044.44 883175.65 4510016.76 883175.29 4510015.29 883170.47 4510010.42</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883148.78 4510070.87 883155.79 4510077.84 883164.94 4510068.64 883157.87 4510061.73 883148.78 4510070.87</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883180.54 4510020.55 883178.54 4510020.20 883151.17 4510047.82 883151.63 4510049.41 883156.59 4510054.44 883157.90 4510054.56 883185.72 4510026.89 883185.36 4510025.41 883180.54 4510020.55</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="7">883174.83 4510079.28 883167.76 4510072.25 883158.91 4510081.18 883164.94 4510087.41 883168.42 4510083.97 883169.30 4510084.83 883174.83 4510079.28</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883190.75 4510031.40 883188.75 4510031.06 883161.38 4510058.68 883161.84 4510060.26 883166.80 4510065.29 883168.11 4510065.42 883195.93 4510037.74 883195.57 4510036.27 883190.75 4510031.40</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883200.87 4510041.43 883198.87 4510041.09 883171.51 4510068.71 883171.97 4510070.29 883176.93 4510075.32 883178.24 4510075.45 883206.05 4510047.77 883205.69 4510046.30 883200.87 4510041.43</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883184.53 4510088.70 883177.86 4510082.30 883172.61 4510087.67 883179.11 4510094.15 883184.53 4510088.70</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883173.11 4510006.14 883179.70 4510012.56 883183.26 4510008.92 883176.88 4510002.43 883173.11 4510006.14</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883210.89 4510052.16 883208.90 4510051.81 883181.53 4510079.43 883181.99 4510081.02 883186.95 4510086.05 883188.26 4510086.17 883216.08 4510058.50 883215.72 4510057.02 883210.89 4510052.16</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="7">883185.98 4510109.14 883195.00 4510100.08 883187.89 4510093.01 883182.40 4510098.54 883185.87 4510102.00 883182.36 4510105.53 883185.98 4510109.14</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883189.88 4510022.65 883195.38 4510017.07 883189.00 4510010.59 883183.36 4510016.14 883189.88 4510022.65</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883205.37 4510110.17 883198.24 4510103.08 883189.25 4510112.12 883196.38 4510119.21 883205.37 4510110.17</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883220.94 4510062.27 883218.94 4510061.92 883191.57 4510089.54 883192.03 4510091.13 883196.99 4510096.16 883198.30 4510096.28 883226.12 4510068.61 883225.76 4510067.13 883220.94 4510062.27</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883200.19 4510032.77 883207.74 4510025.19 883201.54 4510019.03 883194.01 4510026.60 883200.19 4510032.77</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883216.04 4510121.38 883209.14 4510114.52 883198.45 4510125.27 883205.35 4510132.13 883216.04 4510121.38</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883207.49 4510106.47 883208.92 4510106.53 883236.62 4510078.92 883236.26 4510077.45 883231.43 4510072.58 883229.44 4510072.24 883202.07 4510099.86 883202.53 4510101.44 883207.49 4510106.47</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883204.43 4510036.98 883210.64 4510043.14 883218.17 4510035.56 883211.97 4510029.40 883204.43 4510036.98</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883241.76 4510083.30 883239.76 4510082.96 883212.40 4510110.58 883212.86 4510112.17 883217.82 4510117.19 883219.13 4510117.32 883246.94 4510089.64 883246.58 4510088.17 883241.76 4510083.30</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883220.49 4510053.69 883231.52 4510042.57 883225.31 4510036.41 883214.33 4510047.48 883220.49 4510053.69</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883251.76 4510093.52 883249.76 4510093.18 883222.39 4510120.80 883222.85 4510122.38 883227.81 4510127.41 883229.12 4510127.54 883256.94 4510099.86 883256.58 4510098.39 883251.76 4510093.52</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883235.75 4510046.77 883224.76 4510057.84 883230.93 4510064.06 883241.96 4510052.93 883235.75 4510046.77</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883225.13 4510197.27 883228.59 4510200.73 883260.50 4510168.65 883257.13 4510165.31 883225.13 4510197.27</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883232.42 4510207.73 883261.04 4510179.63 883259.31 4510174.55 883230.80 4510202.99 883232.42 4510207.73</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883261.31 4510103.42 883259.31 4510103.08 883231.95 4510130.70 883232.41 4510132.28 883237.37 4510137.31 883238.68 4510137.44 883266.49 4510109.76 883266.13 4510108.29 883261.31 4510103.42</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883234.64 4510068.10 883240.80 4510074.31 883255.07 4510059.84 883248.83 4510053.80 883234.64 4510068.10</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883271.11 4510113.26 883269.11 4510112.91 883241.74 4510140.53 883242.21 4510142.12 883247.17 4510147.15 883248.48 4510147.27 883276.29 4510119.60 883275.93 4510118.12 883271.11 4510113.26</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883265.50 4510070.22 883259.26 4510064.18 883245.07 4510078.47 883251.23 4510084.69 883265.50 4510070.22</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883256.96 4510156.98 883258.27 4510157.11 883286.09 4510129.43 883285.73 4510127.96 883280.91 4510123.09 883278.91 4510122.75 883251.54 4510150.37 883252.00 4510151.95 883256.96 4510156.98</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883275.53 4510080.40 883269.28 4510074.36 883255.09 4510088.66 883261.26 4510094.87 883275.53 4510080.40</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="9">883267.69 4510167.59 883269.00 4510167.72 883296.82 4510140.04 883296.21 4510138.32 883291.64 4510133.70 883289.64 4510133.36 883262.27 4510160.98 883262.73 4510162.56 883267.69 4510167.59</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883285.33 4510090.36 883279.08 4510084.32 883264.89 4510098.62 883271.05 4510104.84 883285.33 4510090.36</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883295.11 4510100.24 883288.86 4510094.20 883274.67 4510108.49 883280.84 4510114.71 883295.11 4510100.24</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883279.77 4510162.50 883284.47 4510164.12 883297.16 4510151.95 883292.06 4510150.21 883279.77 4510162.50</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883305.37 4510110.94 883299.12 4510104.90 883284.93 4510119.19 883291.09 4510125.41 883305.37 4510110.94</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883319.03 4510117.35 883312.87 4510111.25 883295.00 4510128.91 883301.16 4510135.13 883319.03 4510117.35</gml:posList>
                    </gml:LinearRing>
                </gml:exterior>
                </gml:PolygonPatch>
                <gml:PolygonPatch>
                <gml:exterior>
                    <gml:LinearRing>
                      <gml:posList srsDimension="2" count="5">883302.42 4510141.21 883307.32 4510142.62 883329.05 4510121.07 883324.15 4510119.41 883302.42 4510141.21</gml:posList>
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
        <bu-ext2d:currentUse>1_residential</bu-ext2d:currentUse>
      <bu-ext2d:numberOfBuildingUnits>6</bu-ext2d:numberOfBuildingUnits>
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
          <bu-ext2d:value uom="m2">49039</bu-ext2d:value>
         </bu-ext2d:OfficialArea>
      </bu-ext2d:officialArea>
    </bu-ext2d:Building>
  </gml:featureMember>
</gml:FeatureCollection>
