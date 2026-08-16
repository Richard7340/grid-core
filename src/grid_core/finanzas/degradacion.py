"""Degradación de equipos y coste de los avales.

Dos cosas que un modelo sin experiencia de campo se salta:

**Los equipos pierden rendimiento.** Una fotovoltaica produce algo menos cada año y una
batería pierde capacidad con los ciclos. Modelar veinticinco años con la producción del
primero infla los ingresos de forma acumulativa, y justo en los años finales, que es
donde el descuento ya no los amortigua tanto.

**Los avales cuestan dinero, pero no inmovilizan capital.** Se paga una prima anual al
avalista sobre el importe garantizado, desde que se solicita el acceso hasta la puesta en
marcha. Por eso un proyecto que tarda cinco años en tramitarse cuesta más que uno de dos
aunque el activo sea idéntico: es un coste del tiempo, no del equipo.
"""

from dataclasses import dataclass


@dataclass
class Degradacion:
    """Pérdida anual de rendimiento, como fracción."""

    tecnologia: str
    tasa_anual: float
    fuente: str


DEGRADACION: dict[str, Degradacion] = {
    "FV": Degradacion(
        "FV", 0.005,
        "Garantía de rendimiento habitual de fabricante de módulos: en torno al 0,5% "
        "anual tras el primer año. AJUSTAR con la garantía del módulo elegido.",
    ),
    "EOL": Degradacion(
        "EOL", 0.003,
        "Pérdida de rendimiento por desgaste, menor que en fotovoltaica. AJUSTAR con el "
        "fabricante y el plan de mantenimiento.",
    ),
    "BESS": Degradacion(
        "BESS", 0.025,
        "Pérdida de capacidad por ciclado en química LFP con un ciclo diario. Depende "
        "MUCHO de la profundidad de descarga y de los ciclos reales. AJUSTAR con la "
        "garantía del fabricante, que suele ir por capacidad retenida a X ciclos.",
    ),
    "H2": Degradacion(
        "H2", 0.02,
        "Pérdida de eficiencia del stack del electrolizador. Se sustituye a mitad de "
        "vida, lo que se modela aparte como reinversión. AJUSTAR con el fabricante.",
    ),
    "DC": Degradacion(
        "DC", 0.0,
        "Un centro de datos no degrada su consumo: se renueva por obsolescencia, que se "
        "modela como reinversión y no como pérdida de rendimiento.",
    ),
}


def produccion_del_anio(tecnologia: str, nominal: float, anio: int) -> float:
    """Producción (o capacidad útil) de un año, ya degradada. El año 1 es el nominal."""
    ficha = DEGRADACION[tecnologia]
    return nominal * (1 - ficha.tasa_anual) ** (anio - 1)


def coste_avales(importe_avalado: float, prima_anual: float, anios: float) -> float:
    """Lo que cuesta mantener el aval durante la tramitación.

    `prima_anual` no tiene valor por defecto a propósito: depende del avalista y del
    riesgo de cada promotor, y ponerle un número de oficio sería inventarse un coste
    financiero que luego alguien tomaría por bueno.
    """
    return importe_avalado * prima_anual * anios
