"""Traduce el nombre de una capa al tema de prefactibilidad al que responde.

Cada administración bautiza sus capas a su manera, y ninguna se parece a otra: la misma
pregunta se llama `en_cyl_rednatura2000_zec_vw` en Castilla y León, `zepa` en Murcia,
`WMS_EENN` en Canarias y `ESPAISNATURALS_XARNAT_2000` en Cataluña. Sin esta traducción,
el catálogo es un directorio de 4.961 nombres y no contesta nada.

Cada tema se declara con dos listas: lo que lo identifica y lo que lo descarta. Las
exclusiones no son un adorno defensivo, salen de casos reales del catálogo:

- "Color Natural" (una ortoimagen de Navarra) casaba con red natura
- "Playas Naturales" (País Vasco) casaba con espacio protegido
- "PR-NA 205 ... Cañada de Andia" (un sendero) casaba con vía pecuaria

Añadir un tema o afinar uno es tocar esta tabla, no el código.
"""

import re
import unicodedata

# (patrones que identifican, patrones que descartan)
TEMAS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "red_natura_2000": (
        (r"red\s*natura", r"rednatura", r"\brn\s*2000\b", r"xarnat", r"natura\s*2000",
         r"\bzepa\b", r"\bzec\b", r"\blic\b", r"lugares?\s+de\s+importancia\s+comunitaria"),
        (r"color\s*natural", r"playas?\s*natural", r"hondartza"),
    ),
    "espacios_naturales_protegidos": (
        (r"espacios?\s*naturales?\s*proteg", r"espais\s*naturals", r"espazos?\s*naturais",
         r"lugares?\s*proteg", r"lugares?\s*protex", r"\benp\b", r"\beenn\b",
         r"parques?\s*naturales?", r"parques?\s*nacionales?", r"reservas?\s*natural",
         r"monumentos?\s*natural", r"paisajes?\s*proteg", r"areas?\s*naturales?\s*singular",
         r"red\s*natura", r"rednatura", r"\bzepa\b", r"\bzec\b", r"ramsar", r"humedal"),
        (r"color\s*natural", r"playas?\s*natural", r"hondartza", r"vegetacion",
         r"riesgos?\s*natural", r"patrimonio\s*natural\s*y\s*de\s*la\s*biodiversidad"),
    ),
    "zonas_inundables": (
        (r"inunda", r"inundab", r"\barpsi", r"\bflood\b", r"uholde",
         r"zona\s*(?:de\s*)?flujo\s*preferente", r"riesgo\s*hidr"),
        # La elevación con la que se CALCULAN las zonas inundables no es una capa de
        # inundabilidad. El SNCZI publica "Modelo Digital del Terreno de las ARPSIs":
        # consultarlo no dice si un punto se inunda.
        (r"modelo\s*digital\s*del?\s*terreno", r"\bmdt\b", r"gridcoverage"),
    ),
    "vias_pecuarias": (
        (r"v[ií]as?\s*pecuarias?", r"vias_pecuarias", r"\bvvpp\b", r"\bvp[_\s]",
         r"camins?\s*ramaders?", r"cami[ñn]os?\s*ganader", r"\brgvp\b",
         r"dominio\s*p[uú]blico\s*pecuario"),
        # Senderos y rutas que llevan "cañada" en el nombre del itinerario.
        (r"\bpr[-_\s]?[a-z]{2}\b", r"sendero", r"ruta\s", r"gr[-_\s]?\d"),
    ),
    "montes_utilidad_publica": (
        (r"montes?\s*de\s*utilidad", r"montes?\s*up\b", r"\bmup\b", r"propiedad\s*montes",
         r"montes?\s*p[uú]blicos?", r"forests?\s*publiques", r"montes?\s*vecinais",
         r"montes?\s*consorciados?", r"^montes?$", r"montes\d*$"),
        (r"inventario\s*forestal", r"combustible"),
    ),
    "patrimonio_cultural": (
        (r"patrimonio\s*cultural", r"patrimoni\s*cultural", r"\bbic\b", r"\bbrl\b",
         r"bienes?\s*de\s*inter[eé]s\s*cultural", r"arqueolog", r"arqueol[oó]xic",
         r"yacimientos?", r"jaciments?", r"paleontolog", r"conjuntos?\s*hist[oó]ric",
         r"\bcgpha\b", r"servidumbre\s*arqueol", r"kultura"),
        (),
    ),
    "planeamiento_urbanistico": (
        (r"planeamiento", r"planejament", r"urbanismo", r"urbanistic", r"urbanístic",
         r"clasificaci[oó]n\s*d[еe]l?\s*suelo", r"clasificacion", r"calificaci[oó]n\s*d[еe]l?\s*suelo",
         r"\bmuib\b", r"\bmuc\b", r"ordenanzas?", r"suelo\s*no\s*urbanizable",
         r"clases?\s*(?:de\s*)?suelo", r"classificaci[oó]", r"sol\s*rustic",
         r"ordenaci[oó]n\s*(del\s*)?territorio", r"plangintza"),
        (r"ocupaci[oó]n\s*del\s*suelo", r"usos?\s*del\s*suelo\s*agr"),
    ),
    "dominio_publico_hidraulico": (
        # "fluxo" es gallego y "flux" catalán: sin ellos, Galicia se queda sin un
         # dato bloqueante. Y el cauce público cartográfico es como lo llama el
         # Cantábrico a la estimación del dominio público.
         (r"dominio\s*p[uú]blic[oa]?\s*hidr", r"\bdph\b", r"cauces?\s*deslind",
         r"deslinde\s*d[еe]l?\s*dph", r"zona\s*(?:de\s*)?flu[jx]o\s*preferente",
         r"zona\s*(?:de\s*)?policia", r"cauce\s*p[uú]blico", r"servidumbre\s*y\s*policia"),
        (),
    ),
    "carreteras": (
        (r"roadtransport", r"roadlink", r"red\s*viaria", r"redviaria", r"carreteras?",
         r"autov[ií]as?", r"autopistas?"),
        # Los caminos rurales no generan servidumbre de carretera.
        (r"caminos?\s*rural", r"pistas?\s*forestal", r"camins?\s*rurals?"),
    ),
    "servidumbre_ferroviaria": (
        (r"railway", r"ferroviari", r"\badif\b", r"railtransport"),
        (),
    ),
    "catastro": (
        (r"cadastralparcel", r"parcela\s*catastral", r"catastro", r"cadastr"),
        (),
    ),
}

_COMPILADO = {
    tema: (
        [re.compile(p, re.IGNORECASE) for p in positivos],
        [re.compile(p, re.IGNORECASE) for p in negativos],
    )
    for tema, (positivos, negativos) in TEMAS.items()
}


def _sin_tildes(texto: str) -> str:
    """Los nombres llegan con y sin tilde ('vias'/'vías'), y hay que casar los dos."""
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def clasificar(nombre: str, titulo: str = "") -> set[str]:
    """Los temas de prefactibilidad a los que responde una capa. Vacío si ninguno."""
    crudo = f"{nombre} {titulo}"
    # Los separadores técnicos (_ . :) esconden palabras: 'IDEM_MA_VIAS_PECUARIAS'.
    texto = _sin_tildes(re.sub(r"[_.:\-]+", " ", crudo)).lower()

    encontrados = set()
    for tema, (positivos, negativos) in _COMPILADO.items():
        if any(p.search(texto) for p in positivos) and not any(n.search(texto) for n in negativos):
            encontrados.add(tema)
    return encontrados
