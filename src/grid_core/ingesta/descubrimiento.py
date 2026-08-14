"""Localizar en la página de la distribuidora el enlace de cada periodo.

No se adivina la URL: el día de publicación varía cada mes (e-distribución ha usado
el 01, 03, 04, 05 y 09) y en UFD la carpeta no siempre coincide con el mes del dato.
Lo robusto es leer la página y quedarse con el enlace real.
"""

import re
from urllib.parse import unquote, urljoin

PATRON_ENLACE = re.compile(r'href=["\']([^"\']+\.(?:csv|xlsx))["\']', re.IGNORECASE)
PATRON_FECHA = re.compile(r"(20\d{2})[_-](\d{2})[_-](\d{2})")


def periodo_de(nombre: str) -> str | None:
    """'2026_08_03_R1299_generación.csv' → '2026-08'."""
    encontrado = PATRON_FECHA.search(unquote(nombre))
    if not encontrado:
        return None
    return f"{encontrado.group(1)}-{encontrado.group(2)}"


def enlaces_de_capacidad(html: str, base: str, preferir: str = "csv") -> dict[str, str]:
    """Devuelve {periodo: url absoluta}, prefiriendo el formato indicado.

    Las distribuidoras publican CSV, que es lo más cómodo. REE publica los dos, pero solo
    su Excel trae las hojas de Leyenda y Zonas, y las zonas dicen qué nudos comparten
    capacidad: sin ellas, un nudo en bolsa compartida está mal contado. Si el formato
    preferido no está para un periodo, se coge el que haya.
    """
    sufijo = "." + preferir.lower().lstrip(".")
    encontrados: dict[str, str] = {}

    for href in PATRON_ENLACE.findall(html):
        periodo = periodo_de(href)
        if not periodo:
            continue

        url = urljoin(base, href)
        anterior = encontrados.get(periodo)
        if anterior is None:
            encontrados[periodo] = url
        elif url.lower().endswith(sufijo) and not anterior.lower().endswith(sufijo):
            encontrados[periodo] = url

    return encontrados
