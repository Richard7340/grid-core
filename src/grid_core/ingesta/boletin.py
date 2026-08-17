"""Convierte la prosa de un boletín oficial en un proyecto con campos.

Cada comunidad publica sus proyectos cuando alcanzan una fase, pero lo hace en párrafos
de prosa administrativa pensados para leerse de uno en uno. Reunidos y estructurados
contestan lo que hoy nadie publica: cuánto se tarda DE VERDAD entre fases, quién está
desarrollando dónde, y cuánta capacidad se está pidiendo en cada nudo.

La prosa administrativa tiene tres trampas, y las tres se han visto en anuncios reales:

- **Las comillas angulares sirven para todo.** El nombre de la planta, el promotor y la
  subestación de conexión van igual entrecomillados. Sólo lo que va DELANTE los distingue.
- **"Hibridación" no es una tecnología.** Es una planta existente que añade
  almacenamiento. Contarla como proyecto nuevo duplicaría la capacidad del nudo.
- **Una prórroga ambiental no es una fase.** El proyecto no ha avanzado; le han estirado
  la vigencia de un permiso. Contarla como fase falsearía la medición de plazos, que es
  justo para lo que sirve todo esto.

Lo que el anuncio no diga se queda vacío. Un promotor deducido "por contexto" acabaría
en una estadística de cuota de mercado.
"""

import re
from dataclasses import dataclass

# Cada fase, con lo que la delata en el texto. El orden importa: se prueba de arriba
# abajo y gana la primera, porque un anuncio de construcción suele nombrar también la
# autorización previa que ya obtuvo.
FASES = (
    ("denegacion", r"denegaci[óo]n de la autorizaci[óo]n|se deniega"),
    ("prorroga_ambiental", r"pr[óo]rroga de la vigencia"),
    ("declaracion_impacto", r"(?:declaraci[óo]n|informe) de impacto ambiental"),
    ("informacion_publica", r"somete a informaci[óo]n p[úu]blica|informaci[óo]n p[úu]blica relativa"),
    ("autorizacion_construccion", r"autorizaci[óo]n administrativa de construcci[óo]n"),
    ("autorizacion_previa", r"autorizaci[óo]n administrativa previa"),
    ("puesta_en_servicio", r"acta de puesta en servicio|autorizaci[óo]n de explotaci[óo]n"),
)

# Ni una prórroga ni una denegación miden avance: la primera alarga un permiso que ya
# existía, y la segunda cierra el expediente en vez de moverlo a la fase siguiente.
FASES_QUE_NO_MIDEN_PLAZO = ("prorroga_ambiental", "denegacion")

# El orden manda: un anuncio de electrolizadora nombra la fotovoltaica que la alimenta, y
# uno de eólica puede citar la solar con la que se hibrida. Gana lo que el proyecto ES.
TECNOLOGIAS = (
    ("H2", r"electrolizador|hidr[óo]geno"),
    ("EOL", r"e[óo]lic[ao]|aerogenerador"),
    ("FV", r"fotovoltaic[ao]|solar fotovoltaic|energ[íi]a solar"),
    ("BESS", r"almacenamiento|bater[íi]as"),
)

# Una forma societaria al final delata a un promotor aunque no lleve delante el
# "promovido por" que normalmente lo identifica: «Planta FV102, S.L.» parece el nombre
# de una planta y no lo es.
FORMA_SOCIETARIA = r",?\s*(?:S\.?L\.?U?\.?|S\.?A\.?U?\.?|S\.?C\.?|S\.?COOP\.?)\s*$"

# Por encima de esto, una potencia en un anuncio es casi con seguridad un error de
# puntuación y no una instalación real. Caso visto en el BOCYL: «una instalación de
# almacenamiento de 20.367 MW», que en español son veinte mil megavatios de baterías.
# El techo se pone muy por encima de los 50 MW de la competencia autonómica para no
# marcar como dudoso un proyecto grande de competencia estatal, que sí existe.
POTENCIA_MAXIMA_PLAUSIBLE_MW = 1000.0

# Lo que precede a unas comillas angulares y revela qué hay dentro.
ANTES_DEL_PROMOTOR = r"promovid[ao]s? por|promotor[a]?:?"
ANTES_DEL_NUDO = r"hasta|subestaci[óo]n|conexi[óo]n (?:a|con)|\bSET\b|nudo"

ENTRECOMILLADO = r"«([^»]+)»"


@dataclass
class ProyectoDeBoletin:
    denominacion: str
    fase: str
    texto: str
    tecnologia: str | None = None
    potencia_mw: float | None = None
    tension_kv: float | None = None
    municipio: str | None = None
    provincia: str | None = None
    promotor: str | None = None
    nudo_declarado: str | None = None
    es_hibridacion: bool = False
    potencia_literal: str = ""

    @property
    def potencia_dudosa(self) -> bool:
        """¿La cifra que trae el anuncio es imposible para una instalación real?"""
        return (
            self.potencia_mw is not None
            and self.potencia_mw > POTENCIA_MAXIMA_PLAUSIBLE_MW
        )

    @property
    def potencia_para_agregar(self) -> float | None:
        """La potencia que puede sumarse sin falsear un total.

        Una cifra dudosa se deja fuera en vez de corregirse: no se sabe si «20.367 MW»
        quiso decir 20,367 o 20.367, y elegir una lectura sería inventar. Veinte
        gigavatios fantasma falsearían la saturación de un nudo entero.
        """
        return None if self.potencia_dudosa else self.potencia_mw

    @property
    def aviso_de_potencia(self) -> str:
        if not self.potencia_dudosa:
            return ""
        return (
            f"El anuncio dice «{self.potencia_literal} MW», que excede lo plausible para "
            f"una instalación. Probable error de puntuación en el boletín: no se corrige "
            f"porque no se puede saber qué lectura quiso decir. Verificar en la fuente."
        )

    @property
    def cuenta_para_plazos(self) -> bool:
        """Si esta publicación sirve para medir cuánto tarda un proyecto en avanzar."""
        return self.fase not in FASES_QUE_NO_MIDEN_PLAZO


def _numero(texto: str) -> float:
    """La coma decimal española: '47,66' es 47.66, no cuarenta y siete mil."""
    return float(texto.replace(".", "").replace(",", "."))


def _fase(texto: str) -> str | None:
    for nombre, patron in FASES:
        if re.search(patron, texto, re.IGNORECASE):
            return nombre
    return None


def _tecnologia(texto: str, es_hibridacion: bool) -> str | None:
    if es_hibridacion:
        # Una hibridación añade almacenamiento a una planta que ya existe: su régimen
        # administrativo es el del almacenamiento hibridado, no el de una planta nueva.
        return "BESS_HIB"
    for nombre, patron in TECNOLOGIAS:
        if re.search(patron, texto, re.IGNORECASE):
            return nombre
    return None


def _entrecomillados_con_contexto(texto: str) -> list[tuple[str, str]]:
    """Cada texto entre comillas angulares, con las palabras que lo preceden."""
    salida = []
    for encontrado in re.finditer(ENTRECOMILLADO, texto):
        antes = texto[max(0, encontrado.start() - 40): encontrado.start()]
        salida.append((encontrado.group(1).strip(), antes))
    return salida


def _reparte_entrecomillados(texto: str) -> dict[str, str | None]:
    """Decide cuál de los entrecomillados es la planta, cuál el promotor y cuál el nudo.

    Se resuelve por lo que va delante porque el propio entrecomillado no lo dice: «Boedo
    2», «SET Boedo» y «Vals Energy Power, S.L.» son tipográficamente idénticos.
    """
    denominacion = promotor = nudo = None

    for valor, antes in _entrecomillados_con_contexto(texto):
        if re.search(ANTES_DEL_PROMOTOR, antes, re.IGNORECASE) or re.search(
            FORMA_SOCIETARIA, valor, re.IGNORECASE
        ):
            promotor = promotor or valor
        elif re.search(ANTES_DEL_NUDO, antes, re.IGNORECASE) or valor.upper().startswith("SET "):
            nudo = nudo or valor
        else:
            denominacion = denominacion or valor

    return {"denominacion": denominacion, "promotor": promotor, "nudo": nudo}


def _lugar(texto: str) -> tuple[str | None, str | None]:
    """'en el término municipal de Vitigudino (Salamanca)' → municipio y provincia."""
    encontrado = re.search(
        r"t[ée]rmino[s]? municipal(?:es)? de ([^,.(]+?)\s*(?:\(([^)]+)\))?\s*[,.]",
        texto,
        re.IGNORECASE,
    )
    if not encontrado:
        return None, None
    municipio = encontrado.group(1).strip()
    provincia = encontrado.group(2).strip() if encontrado.group(2) else None
    return municipio, provincia


def extraer_proyecto(texto: str) -> ProyectoDeBoletin | None:
    """Un proyecto a partir del texto de un anuncio, o None si el anuncio no lo es.

    Exige fase Y denominación: sin las dos no hay nada que medir ni que identificar, y
    guardar un registro a medias ensuciaría la estadística sin aportar un caso.
    """
    fase = _fase(texto)
    if fase is None:
        return None

    piezas = _reparte_entrecomillados(texto)
    if not piezas["denominacion"]:
        return None

    es_hibridacion = bool(re.search(r"hibridaci[óo]n", texto, re.IGNORECASE))
    municipio, provincia = _lugar(texto)

    # La potencia lleva MW; la tensión lleva kV. Buscarlas por separado evita que los
    # "30 kV" de una línea de evacuación acaben contados como potencia de la planta.
    potencia = re.search(r"(\d+(?:[.,]\d+)?)\s*MW", texto, re.IGNORECASE)
    tension = re.search(r"(\d+(?:[.,]\d+)?)\s*kV", texto, re.IGNORECASE)

    return ProyectoDeBoletin(
        denominacion=piezas["denominacion"],
        fase=fase,
        texto=texto,
        tecnologia=_tecnologia(texto, es_hibridacion),
        potencia_mw=_numero(potencia.group(1)) if potencia else None,
        potencia_literal=potencia.group(1) if potencia else "",
        tension_kv=_numero(tension.group(1)) if tension else None,
        municipio=municipio,
        provincia=provincia,
        promotor=piezas["promotor"],
        nudo_declarado=piezas["nudo"],
        es_hibridacion=es_hibridacion,
    )
