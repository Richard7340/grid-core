"""Localizar en la página de la distribuidora el enlace de cada periodo.

No se adivina la URL: el día de publicación varía cada mes (e-distribución ha usado
el 01, 03, 04, 05 y 09) y en UFD la carpeta no siempre coincide con el mes del dato.
Lo robusto es leer la página y quedarse con el enlace real.

Hay dos maneras de publicar un fichero, y la página dice cuál usa:

- Con extensión en el nombre, que es lo normal.
- Sin extensión, como i-DE, que cuelga sus datos de rutas Liferay
  (`/documents/d/guest/2026_08_03_r1-001_generacion-1-`). Ahí el formato lo declara el
  icono que va dentro del enlace: `csv-svg`, `xlsx-svg` o `pdf-svg`. Se lee de ahí y no
  del sufijo `-1-`, que es un número de versión de Liferay y no significa nada.
"""

import re
from urllib.parse import unquote, urljoin

PATRON_ENLACE = re.compile(r'href=["\']([^"\']+\.(?:csv|xlsx))["\']', re.IGNORECASE)
PATRON_ENLACE_CON_ICONO = re.compile(
    r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>\s*'
    r'<img[^>]+src=["\'][^"\']*/(csv|xlsx|pdf)-svg["\']',
    re.IGNORECASE,
)
PATRON_FECHA = re.compile(r"(20\d{2})[_-](\d{2})[_-](\d{2})")

# El PDF de estas páginas es el mapa dibujado, no una tabla: no se puede ingerir.
FORMATOS_INGERIBLES = ("csv", "xlsx")


def periodo_de(nombre: str) -> str | None:
    """'2026_08_03_R1299_generación.csv' → '2026-08'."""
    encontrado = PATRON_FECHA.search(unquote(nombre))
    if not encontrado:
        return None
    return f"{encontrado.group(1)}-{encontrado.group(2)}"


def _candidatos(html: str, base: str):
    """(periodo, url absoluta, formato) de cada enlace de datos de la página."""
    for href, icono in PATRON_ENLACE_CON_ICONO.findall(html):
        periodo = periodo_de(href)
        if periodo:
            yield periodo, urljoin(base, href), icono.lower()

    for href in PATRON_ENLACE.findall(html):
        periodo = periodo_de(href)
        if periodo:
            yield periodo, urljoin(base, href), href.rsplit(".", 1)[-1].lower()


def enlaces_de_capacidad(html: str, base: str, preferir: str = "csv") -> dict[str, str]:
    """Devuelve {periodo: url absoluta}, prefiriendo el formato indicado.

    Las distribuidoras publican CSV, que es lo más cómodo. REE publica los dos, pero solo
    su Excel trae las hojas de Leyenda y Zonas, y las zonas dicen qué nudos comparten
    capacidad: sin ellas, un nudo en bolsa compartida está mal contado. Si el formato
    preferido no está para un periodo, se coge el otro formato ingerible que haya.

    Un mes publicado solo en PDF no aparece: el PDF es el mapa, no el dato.
    """
    preferido = preferir.lower().lstrip(".")
    mejor: dict[str, tuple[str, str]] = {}

    for periodo, url, formato in _candidatos(html, base):
        if formato not in FORMATOS_INGERIBLES:
            continue

        anterior = mejor.get(periodo)
        if anterior is None or (formato == preferido and anterior[1] != preferido):
            mejor[periodo] = (url, formato)

    return {periodo: url for periodo, (url, _) in mejor.items()}
