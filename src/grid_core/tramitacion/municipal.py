"""Lo que depende del ayuntamiento: no se puede catalogar, pero sí anticipar.

Hay más de ocho mil ayuntamientos y cada uno tiene sus ordenanzas, así que catalogarlos es
imposible. Pero sí se le puede decir a un promotor **qué va a tener que pedir** en el suyo
y **qué tributos le van a cobrar**, para que lo pregunte y lo presupueste en vez de
descubrirlo con la obra empezada.

El ICIO es el caso de libro: un porcentaje sobre el presupuesto de ejecución material que
fija cada ayuntamiento dentro del techo que marca la ley de haciendas locales. No podemos
saber el de cada municipio, pero sí decir que existe, cuál es el máximo y sobre qué se
aplica. En una planta de diez millones, la diferencia entre el 2% y el 4% son doscientos
mil euros que no suelen estar en el modelo.
"""

from dataclasses import dataclass

# Techo del tipo de gravamen del ICIO en el texto refundido de la Ley Reguladora de las
# Haciendas Locales. Cada ayuntamiento fija el suyo por debajo.
ICIO_TIPO_MAXIMO = 0.04


@dataclass
class TramiteMunicipal:
    nombre: str
    cuando: str
    ayuda: str
    varia_por_municipio: bool = True
    tecnologias: tuple[str, ...] = ()   # vacío = aplica a todas


TRAMITES_MUNICIPALES: list[TramiteMunicipal] = [
    TramiteMunicipal(
        "Licencia municipal de obras",
        "antes de empezar la construcción",
        "La concede el ayuntamiento tras comprobar que el proyecto encaja con su "
        "planeamiento. Los plazos y la documentación varían mucho de un municipio a otro.",
    ),
    TramiteMunicipal(
        "ICIO (impuesto sobre construcciones, instalaciones y obras)",
        "al obtener la licencia de obras",
        f"Porcentaje sobre el presupuesto de ejecución material. Cada ayuntamiento fija "
        f"su tipo, con un máximo legal del {ICIO_TIPO_MAXIMO:.0%}. Hay que preguntarlo: en "
        f"una planta grande, la diferencia entre municipios son cientos de miles de euros.",
    ),
    TramiteMunicipal(
        "Tasa por licencia urbanística",
        "al solicitar la licencia",
        "Tasa por la tramitación, distinta del ICIO. La fija la ordenanza municipal.",
    ),
    TramiteMunicipal(
        "IBI de la instalación",
        "anual, una vez en servicio",
        "Impuesto sobre bienes inmuebles de características especiales. Es un coste "
        "recurrente que muchos modelos olvidan y que se paga toda la vida del proyecto.",
    ),
    TramiteMunicipal(
        "Canon o compensación municipal",
        "según convenio, si lo hay",
        "Algunos ayuntamientos negocian una compensación por la implantación. No es "
        "obligatoria por ley, pero es habitual y conviene contar con ella.",
    ),
    TramiteMunicipal(
        "Licencia de actividad",
        "antes de la puesta en servicio",
        "Necesaria en instalaciones con actividad industrial o riesgo asociado.",
        tecnologias=("H2", "DC", "BESS"),
    ),
]


def tramites_de(tecnologia: str) -> list[TramiteMunicipal]:
    """Los trámites municipales que le tocan a esa tecnología."""
    return [
        t for t in TRAMITES_MUNICIPALES
        if not t.tecnologias or tecnologia in t.tecnologias
    ]


def coste_municipal_estimado(
    presupuesto_ejecucion_eur: float, tipo_icio: float | None = None
) -> dict:
    """Lo que se puede estimar de los tributos municipales.

    Sin conocer el tipo del municipio se usa el máximo legal y se avisa: es lo único
    honesto y además lo prudente para un presupuesto. Quedarse corto en un impuesto es
    peor que sobrar.
    """
    usa_maximo = tipo_icio is None
    tipo = ICIO_TIPO_MAXIMO if usa_maximo else tipo_icio

    return {
        "icio_eur": presupuesto_ejecucion_eur * tipo,
        "tipo_aplicado": tipo,
        "aviso": (
            f"Calculado con el tipo MÁXIMO legal del {ICIO_TIPO_MAXIMO:.0%}: el del "
            f"municipio puede ser menor. Consúltese su ordenanza fiscal."
            if usa_maximo else
            f"Calculado con el tipo aportado ({tipo:.2%})."
        ),
    }
