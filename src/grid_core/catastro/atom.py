"""El navegador del ATOM de Catastro: saber qué descargar antes de descargarlo.

Son unos 8.100 municipios repartidos en 56 oficinas territoriales. Bajarlos a lo bruto
sería lento y maleducado con un servicio público, así que este módulo permite pedir solo
lo que hace falta: una provincia, un municipio suelto, o los de una zona concreta.

Dos reglas:

- **La URL se lee del feed, no se construye.** El patrón parece deducible del código de
  municipio y de hecho lo es, pero si Catastro cambia la ruta hay que enterarse en vez de
  seguir pidiendo a ciegas y recibir 404 silenciosos.

- **Una entrada rota no tumba el lote.** Un municipio mal publicado se salta; perder una
  provincia entera por un enlace ausente sería mucho peor.

Nota sobre el certificado: Catastro lo firma la FNMT, cuya CA no está en el almacén de
macOS. `curl` falla, pero el almacén de Python sí la incluye, así que aquí se usa
`urllib` y nunca se desactiva la verificación.
"""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

ATOM = "{http://www.w3.org/2005/Atom}"
FEED_RAIZ = "https://www.catastro.hacienda.gob.es/INSPIRE/buildings/ES.SDGC.BU.atom.xml"

# El título de un municipio viene como «03003-AGRES buildings».
TITULO_MUNICIPIO = re.compile(r"^(\d{5})-(.+?)\s+buildings\s*$", re.I)
# El de una provincia, como «Territorial office 03 Alicante».
TITULO_PROVINCIA = re.compile(r"office\s+(\d{2})\s+(.+)$", re.I)

# Los cuatro territorios FORALES publican su propio ATOM, con otro título y en servidores
# propios. Se reconocen aparte porque perderlos en silencio dejaría fuera cuatro provincias
# enteras, y precisamente donde hay nudos con margen: el País Vasco tiene 70 y Navarra 10.
TITULO_FORAL = re.compile(r"Council\s+of\s+(.+)$", re.I)

CODIGO_FORAL = {
    "araba/álava": "01",
    "gipuzkoa": "20",
    "navarra": "31",
    "bizkaia": "48",
}


@dataclass(frozen=True)
class Provincia:
    codigo: str
    nombre: str
    url: str
    # Los territorios forales tienen catastro propio y su ATOM vive en otro servidor, con
    # otro formato. Se listan igual, pero el ingestor común NO sabe leerlos: hace falta uno
    # por territorio, y eso es mejor saberlo que descubrirlo con cuatro provincias vacías.
    foral: bool = False


@dataclass(frozen=True)
class Municipio:
    codigo: str
    nombre: str
    url: str

    @property
    def provincia(self) -> str:
        """Los dos primeros dígitos, para agrupar sin volver al feed raíz."""
        return self.codigo[:2]


def _a_https(url: str) -> str:
    """El feed publica las rutas en http y el servidor redirige: mejor ir directo."""
    return url.replace("http://", "https://", 1) if url.startswith("http://") else url


def _enlace(entrada) -> str | None:
    for enlace in entrada.iter(f"{ATOM}link"):
        href = enlace.get("href")
        if href:
            return _a_https(href)
    return None


def _titulo(entrada) -> str:
    elemento = entrada.find(f"{ATOM}title")
    return elemento.text.strip() if elemento is not None and elemento.text else ""


def leer_provincias(feed: str) -> list:
    """Las oficinas territoriales del feed raíz, incluidas las forales.

    La primera versión solo reconocía el formato «Territorial office NN Nombre» y perdía
    en silencio a Álava, Bizkaia, Gipuzkoa y Navarra, que se titulan «Provincial Council
    of X». Cuatro provincias desaparecidas sin una sola queja del programa.
    """
    raiz = ET.fromstring(feed)
    salida = []
    for entrada in raiz.iter(f"{ATOM}entry"):
        titulo, url = _titulo(entrada), _enlace(entrada)
        if not url:
            continue

        comun = TITULO_PROVINCIA.search(titulo)
        if comun:
            salida.append(Provincia(
                codigo=comun.group(1), nombre=comun.group(2).strip(), url=url,
            ))
            continue

        foral = TITULO_FORAL.search(titulo)
        if foral:
            nombre = foral.group(1).strip()
            salida.append(Provincia(
                codigo=CODIGO_FORAL.get(nombre.lower(), ""),
                nombre=nombre, url=url, foral=True,
            ))
    return salida


def titulos_no_reconocidos(feed: str) -> list:
    """Entradas que ningún patrón supo leer.

    Existe para que un formato nuevo se note. Perder territorios en silencio ya pasó una
    vez, y la única defensa es preguntar explícitamente qué se está tirando.
    """
    raiz = ET.fromstring(feed)
    return [
        titulo for entrada in raiz.iter(f"{ATOM}entry")
        if (titulo := _titulo(entrada))
        and not TITULO_PROVINCIA.search(titulo)
        and not TITULO_FORAL.search(titulo)
    ]


def leer_municipios(feed: str) -> list:
    """Los municipios de un feed provincial.

    Las entradas sin enlace se ignoran: un municipio mal publicado no puede tumbar la
    carga de la provincia entera.
    """
    raiz = ET.fromstring(feed)
    salida = []
    for entrada in raiz.iter(f"{ATOM}entry"):
        casa = TITULO_MUNICIPIO.match(_titulo(entrada))
        url = _enlace(entrada)
        if not casa or not url:
            continue
        salida.append(Municipio(
            codigo=casa.group(1), nombre=casa.group(2).strip(), url=url,
        ))
    return salida


def descargar(url: str, timeout: int = 120) -> bytes:
    """Trae un fichero de Catastro verificando el certificado.

    Se usa urllib y no curl porque la CA de la FNMT está en el almacén de Python y no en
    el del sistema. Desactivar la verificación sería la solución fácil y la equivocada.
    """
    import urllib.request

    with urllib.request.urlopen(_a_https(url), timeout=timeout) as respuesta:
        return respuesta.read()


def provincias() -> list:
    """Las 56 oficinas territoriales, pidiéndolas al feed raíz."""
    return leer_provincias(descargar(FEED_RAIZ).decode("utf-8", errors="replace"))


def municipios_de(provincia: Provincia) -> list:
    return leer_municipios(descargar(provincia.url).decode("utf-8", errors="replace"))
