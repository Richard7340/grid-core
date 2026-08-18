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

class RespuestaNoEsFichero(Exception):
    """Catastro contestó con una página web donde debía venir un fichero.

    Existe como excepción propia porque el fallo llegaba disfrazado de «BadZipFile» varios
    pasos más abajo, y ahí ya no se sabía qué URL lo había provocado.
    """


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


# El XML declara su codificación en la cabecera y los feeds de Catastro vienen en
# ISO-8859-1, no en UTF-8. Forzar UTF-8 con errors="replace" convertía «ALGUEÑA» en
# «ALGUE?A» y la URL construida con ese nombre dejaba de existir: siete municipios
# perdidos por una decodificación silenciosa.
DECLARACION_ENCODING = re.compile(rb'encoding=["\']([\w-]+)["\']', re.I)


def decodificar(crudo: bytes) -> str:
    """El texto de un XML respetando la codificación que él mismo declara."""
    casa = DECLARACION_ENCODING.search(crudo[:200])
    declarada = casa.group(1).decode("ascii") if casa else "utf-8"
    for codificacion in (declarada, "iso-8859-1", "utf-8"):
        try:
            return crudo.decode(codificacion)
        except (UnicodeDecodeError, LookupError):
            continue
    # Último recurso, y solo aquí: si ni siquiera latin-1 funciona, algo va muy mal.
    return crudo.decode("utf-8", errors="replace")


def variantes_de(url: str) -> list:
    """La URL publicada y las alternativas razonables cuando esa no funciona.

    Catastro publica en el feed nombres donde el apóstrofe se ha vuelto un espacio, así que
    «LA VALL D\'EBO» aparece como «LA VALL D  EBO» con dos espacios, mientras la carpeta
    real usa uno. La URL del feed devuelve una página de error.

    Se prueba primero la publicada, siempre: construir rutas a ciegas es justo lo que este
    módulo evita. Esta es una alternativa acotada y comprobada, no una adivinanza.
    """
    import re as _re

    colapsada = _re.sub(r" {2,}", " ", url)
    return [url] if colapsada == url else [url, colapsada]


def descargar(url: str, timeout: int = 120) -> bytes:
    """Trae un fichero de Catastro verificando el certificado.

    Se usa urllib y no curl porque la CA de la FNMT está en el almacén de Python y no en
    el del sistema. Desactivar la verificación sería la solución fácil y la equivocada.
    """
    import urllib.parse
    import urllib.request

    # Los nombres de municipio traen espacios y eñes («03900-ALICANTE ALACANT»), y una URL
    # con un espacio literal no es una URL. Se codifica solo la ruta, dejando intactos los
    # separadores: pasarle la URL entera a quote() rompería el esquema y el dominio.
    partes = urllib.parse.urlsplit(_a_https(url))
    segura = urllib.parse.urlunsplit((
        partes.scheme, partes.netloc,
        urllib.parse.quote(partes.path, safe="/"),
        partes.query, partes.fragment,
    ))

    with urllib.request.urlopen(segura, timeout=timeout) as respuesta:
        datos = respuesta.read()

    # Catastro responde 200 con una página de error en vez de 404, así que un fallo se
    # nota solo mirando el contenido. Sin esta comprobación, el error llegaba disfrazado
    # de «BadZipFile» varios pasos más abajo, donde ya no se sabe qué pidió qué.
    if datos[:15].lower().startswith(b"<!doctype html") or datos[:5].lower() == b"<html":
        raise RespuestaNoEsFichero(
            f"Catastro devolvió una página HTML en vez del fichero: {segura}"
        )
    return datos


def provincias() -> list:
    """Las 56 oficinas territoriales, pidiéndolas al feed raíz."""
    return leer_provincias(decodificar(descargar(FEED_RAIZ)))


def municipios_de(provincia: Provincia) -> list:
    return leer_municipios(decodificar(descargar(provincia.url)))
