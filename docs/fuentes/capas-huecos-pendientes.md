# Lo que falta en el catálogo de capas, y por qué

Estado a 15 de agosto de 2026: **182 de 187 casillas cubiertas (97%)**, sobre 11 temas y
17 comunidades. Este documento no lleva la cuenta a mano; para el estado real:

```python
from grid_core.capas.catalogo import cargar
from grid_core.capas.cobertura import huecos
huecos(cargar("config/capas.json"), TEMAS, CCAA)
```

Lo que sigue explica **por qué** falta cada cosa, que es lo que un listado automático no
puede decir.

## Dominio público hidráulico: falta en 5 comunidades

Aragón, Canarias, Extremadura, La Rioja y Madrid.

Es el hueco que más importa, porque el DPH es **bloqueante**: no se construye encima.

La causa de raíz es que **MITECO está caído en todos sus servicios de agua**, no solo en
el del DPH. Comprobado el 15 de agosto en tres capas distintas (DPHDeslindado,
DPHCartografico y ZI_LaminasZFP): las tres devuelven el mismo `NullReferenceException` de
su aplicación ASP.NET. Y el host nuevo, `gis.miteco.gob.es`, acepta la conexión TCP y la
corta en seco, desde dos IPs españolas distintas.

Sin fuente nacional, la cobertura depende de que cada confederación publique la suya. Se
consiguieron cuatro explorando los servidores ArcGIS que hay **detrás** de sus visores,
porque ninguna publica la URL: Cantábrico, Segura, Miño-Sil y Augas de Galicia. Más
Andalucía y Cataluña, que ya republicaban el dato por su cuenta.

Las que faltan no tienen camino técnico conocido:

| Confederación | Qué se encontró |
|---|---|
| **CH Ebro** | Solo un geoportal antiguo (Dojo/ESRI, ~2010). Sin GetCapabilities. `geoserver.`, `sig.` y `geo.chebro.es` dan 404 |
| **CH Tajo** | Su web remite al visor del SNCZI, que usa el servidor de MITECO que está caído. Sin backend propio |
| **CH Júcar** | Redirecciones 302 sin llegar a un recurso GIS |
| **CH Guadiana** | Sitio vivo, sin backend GIS localizable |
| **Baleares, Canarias** | Sus visores no exponen la URL del servicio en el HTML |

**Cómo cerrarlo**: pedir los datos por sede electrónica a esas confederaciones, o esperar
a que MITECO vuelva — el catálogo lo detectará solo en la siguiente verificación, porque
la entrada sigue registrada con su error.

**Mientras tanto**, en esas cinco comunidades el sistema dice "sin fuente pública
consultable, requiere verificación manual". Nunca "sin afección".

## Capas sin fuente pública en toda España

Están en el catálogo como `sin_fuente_publica`, a propósito. Si no constaran, el análisis
las daría por limpias sin haberlas consultado nunca.

- **Gasoductos y red de hidrocarburos**: Enagás solo ofrece SITGAS, un portal para
  empresas con relación contractual. No hay geoservicio abierto, y es coherente con que
  sea infraestructura crítica.
- **Servidumbres aeronáuticas**: AESA publica un visor web, no un WMS. ENAIRE anunció
  servicios nuevos en julio de 2026 dentro del entorno SWIM, pero no consta que sean de
  acceso abierto.

Ambas requieren comprobación manual en sus visores y así debe declararlo el informe.

## Servicios que existen pero no hablan OGC

El dato está y es el bueno, pero se sirve por la API REST de Esri en vez de por WMS/WFS.
Están registrados con protocolo `ArcGIS-REST` para que conste que existen; consultarlos
pedirá un conector propio.

- **Asturias, planeamiento urbanístico**: su `VisorRPGUR` tiene Clasificación y las
  categorías de suelo urbano, urbanizable y no urbanizable. Su WMSServer da 400 porque
  solo tiene FeatureServer habilitado. Mientras, lo cubre el SIU nacional.
- **CH Miño-Sil**: publica el DPH deslindado y el DPH con zona de servidumbre y de
  policía (versión 2025) únicamente por REST.
- **CH Segura**: su zona de flujo preferente de 2025, la más reciente, solo por REST. La
  de 2022 sí tiene WMS y es la que está activa.

## Cobertura parcial que conviene no confundir

- **Patrimonio en Baleares**: cubierto por los consells de Mallorca y Menorca, cada uno
  con su servicio. **Eivissa y Formentera no tienen geoservicio localizado.**
- **Planeamiento en Galicia**: hay el Plan Básico Autonómico y el Plan de Ordenación do
  Litoral, que son ordenación **territorial**, no el planeamiento urbanístico municipal.
  SIOTUGA publica el municipal, pero por municipio y generado con JavaScript, sin patrón
  de URL estable. Lo cubre el SIU nacional.
- **Montes en Galicia**: la figura equivalente son los Montes Veciñais en Man Común, que
  jurídicamente **no son** Montes de Utilidad Pública. Está catalogado con su nombre real.
- **Vías pecuarias en Canarias y País Vasco**: son competencia insular y foral
  respectivamente, no autonómica. Las cubre el registro nacional.
