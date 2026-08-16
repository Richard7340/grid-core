"""Clasificación urbanística del suelo, según el SIU del Ministerio de Vivienda.

Estar libre de Red Natura no significa que se pueda construir. Los nudos con más capacidad
de España están en Barcelona y Valencia y tienen miles de hectáreas sin afección ambiental
alrededor... que son ciudad. Sin esta capa, el sistema los daría por implantables.

Y no hay un "suelo bueno" único: un parque solar va a suelo no urbanizable y un centro de
datos necesita urbanizable con servicios. Cada tecnología tiene lo suyo.
"""

# Cómo llama el SIU a cada clase, y cómo lo llamamos nosotros.
NORMALIZACION = {
    "SUELO NO URBANIZABLE": "no_urbanizable",
    "SUELO URBANIZABLE DELIMITADO O SECTORIZADO": "urbanizable",
    "SUELO URBANIZABLE NO DELIMITADO O SECTORIZADO": "urbanizable_no_delimitado",
    "SUELO URBANO": "urbano",
    "SUELO URBANO NO CONSOLIDADO": "urbano",
    "SISTEMAS GENERALES Y OTROS": "sistemas_generales",
}

# Dónde puede implantarse cada tecnología. El suelo no urbanizable admite renovables por
# la vía de la utilidad pública; el urbano no, por mucho que esté vacío.
CLASES_ADMISIBLES: dict[str, tuple[str, ...]] = {
    "FV": ("no_urbanizable",),
    "EOL": ("no_urbanizable",),
    "BESS": ("no_urbanizable", "urbanizable"),
    "DC": ("urbanizable", "urbanizable_no_delimitado"),
    "H2": ("urbanizable", "no_urbanizable"),
}


def clase_normalizada(etiqueta: str) -> str:
    """Nuestra clase a partir de la etiqueta del SIU.

    Lo que no reconocemos se marca como desconocido en vez de encajarlo a la fuerza: si
    el SIU cambia sus etiquetas, es mejor no clasificar que clasificar mal.
    """
    return NORMALIZACION.get((etiqueta or "").strip().upper(), "desconocida")


def superficie_admisible(tecnologia: str, por_clase: dict[str, float]) -> float:
    """Hectáreas donde esa tecnología puede implantarse, de las clases que hay.

    El suelo desconocido NO cuenta: darlo por bueno sería aceptar lo que no se ha podido
    clasificar.

    ⚠️ `por_clase` debe traer superficies YA RECORTADAS al anillo que se esté evaluando.
    El WFS del SIU devuelve los polígonos municipales completos que tocan el recuadro de
    consulta, no la parte que cae dentro: sumar sus áreas tal cual da 84.642 ha para un
    anillo de 5 km que solo tiene 7.853. El recorte se hace con ST_Intersection en
    PostGIS antes de llamar aquí.
    """
    admisibles = CLASES_ADMISIBLES[tecnologia]
    return sum(ha for clase, ha in por_clase.items() if clase in admisibles)
