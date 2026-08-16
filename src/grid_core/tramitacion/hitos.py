"""Los hitos administrativos de un proyecto: qué entregar, cuándo, y qué caduca.

Un permiso de acceso no dura para siempre, y un nudo cuya capacidad caduca en dieciocho
meses no vale lo mismo que uno recién otorgado aunque publiquen los mismos MW. Eso no lo
dice ninguna capa ni ningún precio: lo sabe quien ha tramitado, y por eso tiene que estar
en el motor.

El camino tampoco es igual para todos. Una planta pequeña en media tensión no pasa por lo
mismo que un parque de 200 MW con línea propia, y el hidrógeno añade seguridad industrial
que la fotovoltaica no necesita.

Los plazos son ESTIMACIONES. Dependen de la comunidad autónoma, del ayuntamiento y de la
carga de trabajo del órgano que resuelve, y varían mucho. Sirven para comparar
oportunidades entre sí, no para prometer una fecha.
"""

AVISO_PLAZOS = (
    "Los meses indicados son una estimación para comparar oportunidades entre sí. El "
    "plazo real depende de la comunidad autónoma, del ayuntamiento y de la carga del "
    "órgano que resuelve."
)

# Umbrales de competencia. Por encima de 50 MW o conectando a transporte, resuelve la
# Administración General del Estado; por debajo, la comunidad autónoma.
UMBRAL_POTENCIA_ESTATAL_MW = 50.0
UMBRAL_TENSION_TRANSPORTE_KV = 220.0

# Entregables comunes a cualquier instalación de generación o consumo conectada a red.
COMUNES = (
    "Solicitud de permiso de acceso y conexión al gestor de red",
    "Aval o garantía económica ante el gestor",
    "Proyecto técnico firmado por técnico competente",
    "Autorización administrativa previa",
    "Autorización administrativa de construcción",
    "Licencia municipal de obras",
    "Acta de puesta en servicio",
)

RUTA_ADMINISTRATIVA: dict[str, tuple[str, ...]] = {
    "FV": COMUNES + ("Estudio de impacto sobre avifauna y paisaje",),
    "EOL": COMUNES + (
        "Estudio de impacto sobre avifauna y quirópteros, con ciclo anual",
        "Estudio de sombras y ruido sobre núcleos habitados",
        "Informe de servidumbres aeronáuticas",
    ),
    "BESS": COMUNES + (
        "Proyecto de protección contra incendios específico de baterías",
        "Plan de autoprotección",
    ),
    "DC": COMUNES + (
        "Licencia de actividad",
        "Justificación de suministro de agua o refrigeración",
    ),
    "H2": COMUNES + (
        "Autorización de instalación de seguridad industrial",
        "Clasificación de zonas ATEX y protección contra explosiones",
        "Plan de autoprotección y análisis de riesgos",
        "Autorización de vertido o captación de agua",
    ),
}

# Meses estimados de tramitación, sin contar construcción.
BASE_MESES = 18
MESES_POR_EVALUACION_AMBIENTAL = 12
MESES_POR_COMPETENCIA_ESTATAL = 6
MESES_POR_LINEA = 8      # cuando hay línea propia de cierta longitud
KM_LINEA_RELEVANTE = 3.0
UMBRAL_AMBIENTAL_MW = 50.0


def competencia_de(potencia_mw: float, tension_kv: float) -> str:
    """Quién resuelve: la comunidad autónoma o el Estado."""
    if potencia_mw > UMBRAL_POTENCIA_ESTATAL_MW or tension_kv >= UMBRAL_TENSION_TRANSPORTE_KV:
        return "estatal"
    return "autonomica"


def entregables_de(tecnologia: str, potencia_mw: float, tension_kv: float) -> tuple[str, ...]:
    """Todo lo que hay que presentar, según tecnología y tamaño."""
    entregables = list(RUTA_ADMINISTRATIVA[tecnologia])

    if potencia_mw >= UMBRAL_AMBIENTAL_MW:
        entregables.append("Estudio de impacto ambiental y Declaración de Impacto Ambiental")

    if competencia_de(potencia_mw, tension_kv) == "estatal":
        entregables.append("Tramitación ante la Administración General del Estado")

    return tuple(entregables)


def meses_estimados(
    tecnologia: str, potencia_mw: float, tension_kv: float, km_linea: float = 0.0
) -> int:
    """Meses estimados de tramitación. Ver AVISO_PLAZOS antes de usarlo para prometer nada."""
    meses = BASE_MESES

    if potencia_mw >= UMBRAL_AMBIENTAL_MW:
        meses += MESES_POR_EVALUACION_AMBIENTAL
    if competencia_de(potencia_mw, tension_kv) == "estatal":
        meses += MESES_POR_COMPETENCIA_ESTATAL
    if km_linea >= KM_LINEA_RELEVANTE:
        meses += MESES_POR_LINEA

    return meses
