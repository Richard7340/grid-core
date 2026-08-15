"""Sondeo de servicios de capas oficiales (WMS/WFS).

Este módulo existe para que al catálogo solo entre lo que un servidor ha respondido de
verdad. La experiencia que lo motiva:

- El catálogo heredado apuntaba a `wms.mapama.gob.es/sig/Biodiversidad/...`. Ese host
  sigue en pie y responde 200, pero devuelve un error interno de su aplicación a
  cualquier petición: las capas se habían mudado a `geoserver.iepnb.es`. Comprobar solo
  el código HTTP habría dado el servicio por bueno.
- Un filtro espacial con los ejes cambiados devuelve **cero resultados sin dar error**.
  Consultar Doñana contra Red Natura y recibir "sin afección" es el peor fallo posible
  en una prefactibilidad, porque parece un resultado válido.
"""

import re
from dataclasses import dataclass, field

import httpx

# Sin tildes: las cabeceras HTTP viajan en ASCII y httpx revienta con UnicodeEncodeError.
AGENTE = {"User-Agent": "grid-core/0.1 (catalogo de capas oficiales para prefactibilidad)"}
ESPERA = 45.0

# Un CQL con el SRID declarado mantiene el orden natural (longitud, latitud) sea cual sea
# la versión del protocolo. Sin él, WFS 2.0.0 espera (latitud, longitud) y devuelve cero.
PLANTILLA_PUNTO = "SRID=4326;POINT({lon} {lat})"


@dataclass
class Servicio:
    """Lo que un servicio dice de sí mismo, más lo que hemos podido comprobar."""

    url: str
    protocolo: str
    version: str = ""
    titulo: str = ""
    capas: list[tuple[str, str]] = field(default_factory=list)
    estado: str = "sin_sondear"
    detalle: str = ""


def version_de(xml: str) -> str:
    """La versión del servicio, no la de la declaración `<?xml version="1.0"?>`."""
    sin_declaracion = re.sub(r"<\?xml[^>]*\?>", "", xml, count=1)
    encontrado = re.search(r'version="([\d.]+)"', sin_declaracion)
    return encontrado.group(1) if encontrado else ""


# Los servidores ArcGIS envuelven nombre y título en CDATA, y bautizan sus capas con
# números ("13", "14"): ahí el significado vive ENTERO en el título. Perderlo dejaba a
# media España con capas ilegibles.
_TEXTO = r"(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?"


def _contenido(etiqueta: str, xml: str) -> str | None:
    encontrado = re.search(rf"<(?:\w+:)?{etiqueta}>\s*{_TEXTO}\s*</(?:\w+:)?{etiqueta}>", xml, re.DOTALL)
    return encontrado.group(1).strip() if encontrado else None


def titulo_de(xml: str) -> str:
    return _contenido("Title", xml) or ""


def capas_de(xml: str, protocolo: str) -> list[tuple[str, str]]:
    """(nombre, título) de cada capa publicada.

    En WMS las capas que se pueden pedir son las que tienen <Name>; las agrupadoras solo
    llevan <Title> y no sirven para consultar, así que se quedan fuera.
    """
    etiqueta = "FeatureType" if protocolo.upper() == "WFS" else "Layer"

    # En WMS las capas van ANIDADAS unas dentro de otras, así que no se pueden emparejar
    # las etiquetas de apertura y cierre con una expresión regular. Se corta por cada
    # apertura y se mira solo hasta la siguiente: el <Name> que caiga ahí es el suyo.
    trozos = re.split(rf"<(?:\w+:)?{etiqueta}\b", xml)[1:]

    encontradas = []
    for trozo in trozos:
        cabeza = re.split(r"</(?:\w+:)?(?:Layer|FeatureType)>", trozo)[0]
        nombre = _contenido("Name", cabeza)
        if not nombre:
            continue
        encontradas.append((nombre, _contenido("Title", cabeza) or ""))
    return encontradas


def estado_de_respuesta(codigo: int, cuerpo: str, protocolo: str) -> tuple[str, str]:
    """'vivo' | 'sin_capas' | 'error', con el motivo.

    Un 200 no basta: hay servidores que devuelven 200 con la excepción dentro del cuerpo.
    """
    if codigo != 200:
        return "error", f"HTTP {codigo}"

    if "ServiceException" in cuerpo or "ExceptionReport" in cuerpo:
        mensaje = re.search(r"<!\[CDATA\[(.*?)\]\]>", cuerpo, re.DOTALL)
        texto = (mensaje.group(1) if mensaje else cuerpo)[:120].strip()
        return "error", f"excepción del servicio: {re.sub(r'\\s+', ' ', texto)}"

    if not capas_de(cuerpo, protocolo):
        return "sin_capas", "responde pero no publica ninguna capa consultable"

    return "vivo", ""


def sondear(url: str, protocolo: str = "WMS", tiempo_maximo: float = ESPERA) -> Servicio:
    """Pregunta a un servicio qué publica. No lanza: el fallo es parte del resultado."""
    protocolo = protocolo.upper()
    servicio = Servicio(url=url, protocolo=protocolo)

    separador = "&" if "?" in url else "?"
    peticion = f"{url}{separador}service={protocolo}&request=GetCapabilities"

    try:
        with httpx.Client(
            timeout=tiempo_maximo, follow_redirects=True, headers=AGENTE, verify=False
        ) as cliente:
            respuesta = cliente.get(peticion)
    except Exception as error:  # un servicio caído no puede tumbar el sondeo entero
        servicio.estado = "error"
        servicio.detalle = f"{type(error).__name__}: {str(error)[:90]}"
        return servicio

    servicio.estado, servicio.detalle = estado_de_respuesta(
        respuesta.status_code, respuesta.text, protocolo
    )
    if servicio.estado == "vivo":
        servicio.version = version_de(respuesta.text)
        servicio.titulo = titulo_de(respuesta.text)
        servicio.capas = capas_de(respuesta.text, protocolo)
    return servicio
