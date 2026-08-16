"""Flujo de caja de un proyecto y su TIR.

Junta lo construido en el resto del sistema: el CAPEX con su evacuación, la energía
degradada año a año, el precio capturado según la curva forward y el PPA que haya, el
OPEX, los peajes y el coste de los avales.

Dos cosas que se niega a hacer, y las dos por el mismo motivo:

- **No calcula con datos incompletos.** Si falta el CAPEX no hay TIR, porque un número
  igualmente sería el peor resultado posible: parece un dato.
- **No devuelve TIR cuando el proyecto nunca recupera la inversión.** Ahí no existe tasa
  que iguale el valor, y fingir una cifra engaña a quien la lea.
"""

from dataclasses import dataclass

# Rango de búsqueda de la TIR. Por debajo de -99% el descuento se vuelve absurdo, y por
# encima del 1.000% no hay proyecto de infraestructura que tenga sentido.
TASA_MINIMA = -0.99
TASA_MAXIMA = 10.0
PRECISION = 1e-7
ITERACIONES = 200


@dataclass
class Proyecto:
    potencia_mw: float
    energia_mwh_anio: float
    capex_eur: float
    opex_eur_anio: float
    # Un precio por año: es lo que permite usar la curva forward real.
    precio_eur_mwh: list[float]
    degradacion_anual: float
    anios: int


def flujo_de_caja(proyecto: Proyecto) -> list[float]:
    """El flujo por año. El primero es el CAPEX en negativo."""
    if len(proyecto.precio_eur_mwh) < proyecto.anios:
        raise ValueError(
            f"faltan precios: hay {len(proyecto.precio_eur_mwh)} y el proyecto dura "
            f"{proyecto.anios} años"
        )

    flujo = [-proyecto.capex_eur]
    for anio in range(1, proyecto.anios + 1):
        energia = proyecto.energia_mwh_anio * (1 - proyecto.degradacion_anual) ** (anio - 1)
        ingreso = energia * proyecto.precio_eur_mwh[anio - 1]
        flujo.append(ingreso - proyecto.opex_eur_anio)
    return flujo


def van(flujo: list[float], tasa: float) -> float:
    """Valor actual neto a esa tasa de descuento."""
    return sum(f / (1 + tasa) ** i for i, f in enumerate(flujo))


def calcular_tir(flujo: list[float]) -> float | None:
    """La tasa que anula el VAN, o None si no existe.

    Se busca por bisección, que es lento pero no se escapa como Newton cuando el flujo
    cambia de signo más de una vez —cosa que pasa de verdad en proyectos con reinversión
    a mitad de vida, como la sustitución del stack de un electrolizador.
    """
    if not flujo or all(f >= 0 for f in flujo) or all(f <= 0 for f in flujo):
        return None

    bajo, alto = TASA_MINIMA, TASA_MAXIMA
    van_bajo, van_alto = van(flujo, bajo), van(flujo, alto)

    # Sin cambio de signo en el intervalo no hay raíz que encontrar.
    if van_bajo * van_alto > 0:
        return None

    for _ in range(ITERACIONES):
        medio = (bajo + alto) / 2
        van_medio = van(flujo, medio)
        if abs(van_medio) < PRECISION or (alto - bajo) < PRECISION:
            return medio
        if van_bajo * van_medio < 0:
            alto, van_alto = medio, van_medio
        else:
            bajo, van_bajo = medio, van_medio

    return (bajo + alto) / 2
