"""Anillos alrededor de un punto de conexión: qué le afecta y cuánto suelo queda libre.

Responde la pregunta con la que empieza de verdad un proyecto: "quiero plantear un BESS
en este nudo; a 1, 3 y 5 km, ¿qué restricciones hay y qué superficie me queda?".

El número que importa no es si hay afección o no, es **cuánta superficie queda**. Eso es
lo que separa "un nudo con MW libres" de "un proyecto posible", y lo que permite después
estimar los kilómetros de línea de evacuación.

Dos cuidados que este módulo tiene a propósito:

- **Mide en metros, no en grados.** Un radio de 5 km no son los mismos grados en Cádiz
  que en Bilbao. Se proyecta a ETRS89 / UTM del huso que toque antes de medir.
- **Distingue no haber encontrado nada de no haber podido mirar.** Si una capa bloqueante
  no se pudo consultar, la superficie libre no es un número presentable: es un "no se
  sabe". Enseñar un 90% libre porque el servidor de Red Natura estaba caído es la manera
  más cara de equivocarse.
"""

import math
from dataclasses import dataclass

# Los que se usan al prospectar: el entorno inmediato, el radio de una línea corta y el
# límite a partir del cual la evacuación empieza a pesar de verdad en el CAPEX.
RADIOS_POR_DEFECTO = (1000, 3000, 5000)

# Segmentos por cuadrante al dibujar el círculo en PostGIS. Con el valor por defecto (8)
# el buffer de 5 km sale 7.803 ha frente a las 7.854 teóricas: un 0,6% de menos, que se
# colaría entero en el porcentaje de suelo libre. Con 64 el error baja de la milésima.
SEGMENTOS_CIRCULO = 64

# ETRS89 / UTM, que es el sistema oficial en España para medir.
HUSOS = ((-12.0, 25828), (-6.0, 25829), (0.0, 25830))
HUSO_ORIENTAL = 25831


def huso_utm_de(lon: float) -> int:
    """El EPSG en el que hay que proyectar un punto para medirlo en metros."""
    for limite, epsg in HUSOS:
        if lon < limite:
            return epsg
    return HUSO_ORIENTAL


@dataclass
class Anillo:
    radio_m: int
    superficie_m2: float

    @classmethod
    def de_radio(cls, radio_m: int) -> "Anillo":
        return cls(radio_m=radio_m, superficie_m2=math.pi * radio_m**2)


@dataclass
class SuperficieLibre:
    """Cuánto suelo queda dentro del anillo, y si el número se puede enseñar."""

    radio_m: int
    libre_m2: float
    porcentaje_libre: float | None
    es_fiable: bool
    sin_comprobar: tuple[str, ...] = ()

    @property
    def libre_ha(self) -> float:
        """En hectáreas, que es como se habla de suelo."""
        return self.libre_m2 / 10_000


def superficie_libre(
    anillo: Anillo,
    afectada_m2: float,
    comprobado: bool,
    sin_comprobar: tuple[str, ...] = (),
) -> SuperficieLibre:
    """Descuenta lo afectado del anillo.

    `comprobado` en falso significa que alguna capa bloqueante no pudo consultarse. En ese
    caso se devuelve la superficie, pero SIN porcentaje y marcada como no fiable: el dato
    sirve para trabajar, no para presentar.

    La superficie afectada debe venir ya unida geométricamente. Si llega como suma de
    capas que se solapan puede pasarse del anillo, y entonces se corta en cero en vez de
    devolver un negativo sin sentido.
    """
    libre = max(0.0, anillo.superficie_m2 - afectada_m2)

    return SuperficieLibre(
        radio_m=anillo.radio_m,
        libre_m2=libre,
        porcentaje_libre=(libre / anillo.superficie_m2 * 100) if comprobado else None,
        es_fiable=comprobado,
        sin_comprobar=sin_comprobar,
    )
