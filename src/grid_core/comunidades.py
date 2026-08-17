"""Un mismo sitio, un mismo nombre.

Los datos llegan de fuentes que nombran las comunidades a su manera: una distribuidora
escribe "Catalunya", otra "Cataluña", una tercera abrevia "C.León". Mientras cada fuente
viva en su tabla eso no molesta, pero en cuanto se cruzan rompe en silencio: quien filtre
por "Cataluña" ve dos subestaciones en vez de trescientas cincuenta y nueve, y nada avisa.

El caso peligroso es el cruce con la normativa, que usa los nombres oficiales cortos. Un
nudo guardado como "Comunidad de Madrid" no encuentra la legislación de "Madrid", y el
sistema contesta "no hay normativa cargada" con toda naturalidad.

Por eso un nombre desconocido REVIENTA en vez de asignarse a la comunidad más parecida:
un dato en la comunidad equivocada es peor que un dato que falta, porque el que falta se
nota.
"""

# Los nombres oficiales, los mismos que usa `tramitacion.autonomica`. Si estas dos listas
# se separan, el cruce entre red y normativa deja de funcionar sin dar un solo error.
CANONICAS = (
    "Andalucía", "Aragón", "Asturias", "Canarias", "Cantabria", "Castilla y León",
    "Castilla-La Mancha", "Cataluña", "Comunidad Valenciana", "Extremadura", "Galicia",
    "Islas Baleares", "La Rioja", "Madrid", "Murcia", "Navarra", "País Vasco",
)

# Cada variante vista en datos reales, con su forma normalizada como clave.
_VARIANTES = {
    "cataluna": "Cataluña",
    "catalunya": "Cataluña",
    "cleon": "Castilla y León",
    "castillayleon": "Castilla y León",
    "clamancha": "Castilla-La Mancha",
    "castillalamancha": "Castilla-La Mancha",
    "comunidaddemadrid": "Madrid",
    "madrid": "Madrid",
    "regiondemurcia": "Murcia",
    "murcia": "Murcia",
    "illesbalears": "Islas Baleares",
    "islasbaleares": "Islas Baleares",
    "illesballears": "Islas Baleares",
    "comunidadvalenciana": "Comunidad Valenciana",
    "comunitatvalenciana": "Comunidad Valenciana",
    "paisvasco": "País Vasco",
    "euskadi": "País Vasco",
    "navarra": "Navarra",
    "comunidadforaldenavarra": "Navarra",
    "principadodeasturias": "Asturias",
    "asturias": "Asturias",
    "galicia": "Galicia",
    "andalucia": "Andalucía",
    "aragon": "Aragón",
    "canarias": "Canarias",
    "cantabria": "Cantabria",
    "extremadura": "Extremadura",
    "larioja": "La Rioja",
}

_TILDES = str.maketrans("áàäâéèëêíìïîóòöôúùüûñç", "aaaaeeeeiiiioooouuuunc")


def _clave(nombre: str) -> str:
    """Quita lo que no distingue: espacios, puntos, mayúsculas y tildes."""
    limpio = nombre.strip().lower().translate(_TILDES)
    return "".join(c for c in limpio if c.isalnum())


def canonica(nombre: str) -> str:
    """El nombre oficial de una comunidad, venga como venga escrito.

    Revienta si no la reconoce. Adivinar la más parecida metería subestaciones reales en
    una comunidad que no es, y ese error no se ve nunca desde fuera.
    """
    clave = _clave(nombre)
    if clave in _VARIANTES:
        return _VARIANTES[clave]
    raise KeyError(
        f"comunidad no reconocida: '{nombre}'. Añádela a _VARIANTES en vez de dejar que "
        f"el dato caiga en la más parecida."
    )


def sin_reconocer(nombres: list[str]) -> list[str]:
    """Cuáles de estos nombres no sabemos a qué comunidad pertenecen.

    Para auditar una carga entera antes de cruzarla, sin ir parando en el primer fallo.
    """
    pendientes = []
    for nombre in nombres:
        if _clave(nombre) not in _VARIANTES:
            pendientes.append(nombre)
    return pendientes


def sql_de_normalizacion(columna: str = "ccaa") -> str:
    """El mismo mapeo, en SQL, para las vistas y las consultas de la plataforma.

    Se genera desde `_VARIANTES` a propósito: mantener el mapeo a mano en dos sitios
    garantiza que un día se separen y que el cruce empiece a fallar solo en uno.
    """
    ramas = "\n".join(
        f"        WHEN {_expresion_limpia(columna)} = '{clave}' THEN '{oficial}'"
        for clave, oficial in sorted(_VARIANTES.items())
    )
    return f"CASE\n{ramas}\n        ELSE NULL\n    END"


def _expresion_limpia(columna: str) -> str:
    """El equivalente en SQL de `_clave`: minúsculas, sin tildes y sin puntuación."""
    return (
        f"regexp_replace(lower(translate({columna}, "
        f"'áàäâéèëêíìïîóòöôúùüûñç', 'aaaaeeeeiiiioooouuuunc')), '[^a-z0-9]', '', 'g')"
    )
