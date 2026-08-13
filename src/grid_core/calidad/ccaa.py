"""Resolución de la comunidad autónoma a partir de la provincia.

La tabla procede del parser de distribuidoras del proyecto capacidad_REE
(torre:~/Desktop/THE_CODEX_MAX_MIN/renovables/02_modulos/capacidad_REE/src/parsers/distri_parser.py),
donde ya estaba probada contra los ficheros reales de las distribuidoras.
Se transcribe tal cual, sin añadir ni quitar entradas.
"""

import unicodedata

PROVINCIA_A_CCAA: dict[str, str] = {
    # Andalucía
    "almería": "Andalucía", "cádiz": "Andalucía", "córdoba": "Andalucía",
    "granada": "Andalucía", "huelva": "Andalucía", "jaén": "Andalucía",
    "málaga": "Andalucía", "sevilla": "Andalucía",
    # Aragón
    "huesca": "Aragón", "teruel": "Aragón", "zaragoza": "Aragón",
    # Asturias
    "asturias": "Asturias",
    # Baleares
    "balears, illes": "Islas Baleares", "illes balears": "Islas Baleares",
    "baleares": "Islas Baleares", "mallorca": "Islas Baleares",
    # Canarias
    "palmas, las": "Canarias", "las palmas": "Canarias",
    "santa cruz de tenerife": "Canarias", "tenerife": "Canarias",
    # Cantabria
    "cantabria": "Cantabria",
    # Castilla y León
    "ávila": "Castilla y León", "burgos": "Castilla y León",
    "león": "Castilla y León", "palencia": "Castilla y León",
    "salamanca": "Castilla y León", "segovia": "Castilla y León",
    "soria": "Castilla y León", "valladolid": "Castilla y León",
    "zamora": "Castilla y León",
    # Castilla-La Mancha
    "albacete": "Castilla-La Mancha", "ciudad real": "Castilla-La Mancha",
    "cuenca": "Castilla-La Mancha", "guadalajara": "Castilla-La Mancha",
    "toledo": "Castilla-La Mancha",
    # Cataluña
    "barcelona": "Cataluña", "girona": "Cataluña",
    "lleida": "Cataluña", "tarragona": "Cataluña",
    # Comunidad Valenciana
    "alicante": "Comunidad Valenciana", "castellón": "Comunidad Valenciana",
    "valencia": "Comunidad Valenciana", "valencia/valència": "Comunidad Valenciana",
    "valència": "Comunidad Valenciana",
    # Extremadura
    "badajoz": "Extremadura", "cáceres": "Extremadura",
    # Galicia
    "coruña, a": "Galicia", "a coruña": "Galicia", "lugo": "Galicia",
    "ourense": "Galicia", "orense": "Galicia", "pontevedra": "Galicia",
    # Madrid
    "madrid": "Comunidad de Madrid",
    # Murcia
    "murcia": "Región de Murcia",
    # Navarra
    "navarra": "Navarra",
    # País Vasco
    "álava": "País Vasco", "araba/álava": "País Vasco",
    "guipúzcoa": "País Vasco", "gipuzkoa": "País Vasco",
    "vizcaya": "País Vasco", "bizkaia": "País Vasco",
    # La Rioja
    "rioja, la": "La Rioja", "la rioja": "La Rioja",
    # Ceuta y Melilla
    "ceuta": "Ceuta", "melilla": "Melilla",
}


def _normalizar(texto: str) -> str:
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return sin_tildes.strip().lower()


_INDICE = {_normalizar(k): v for k, v in PROVINCIA_A_CCAA.items()}


def ccaa_de_provincia(provincia: str | None) -> str | None:
    """Devuelve la CCAA de una provincia, o None si no se conoce.

    El master usa las grafías bilingües del INE con barra ('Alicante/Alacant',
    'Araba/Álava'). La tabla de origen solo recogía algunas, así que si el nombre
    completo no está, se prueba cada lado de la barra por separado. Eso resuelve la
    clase entera en lugar de ir añadiendo alias de uno en uno.
    """
    if not provincia:
        return None

    directa = _INDICE.get(_normalizar(provincia))
    if directa:
        return directa

    for parte in provincia.split("/"):
        encontrada = _INDICE.get(_normalizar(parte))
        if encontrada:
            return encontrada

    return None
