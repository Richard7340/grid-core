"""Contratos de compraventa a plazo (PPA) dentro del motor.

Un desarrollador profesional casi nunca vende toda su energía a mercado: firma un PPA por
una parte de la producción, durante unos años, a un precio cerrado. En hidrógeno, centros
de datos o la carga de un BESS ocurre lo simétrico, se compra a plazo para protegerse de
las subidas.

Valorar una oportunidad ignorando esto da un resultado que no se parece al negocio real:
un proyecto con el 80% vendido a precio fijo es otro proyecto, con otro riesgo y otra TIR.
"""

from dataclasses import dataclass

TIPOS = ("venta", "compra")


@dataclass
class PPA:
    tipo: str            # venta (genera y vende) | compra (consume y compra)
    precio_eur_mwh: float
    anio_inicio: int
    anio_fin: int
    # Qué parte de la energía cubre. 0,8 deja el 20% restante a mercado.
    cobertura: float = 1.0
    contraparte: str = ""

    def __post_init__(self):
        if self.tipo not in TIPOS:
            raise ValueError(f"tipo debe ser uno de {TIPOS}")
        if self.anio_fin < self.anio_inicio:
            raise ValueError("el año de fin no puede ser anterior al de inicio")
        if not 0 < self.cobertura <= 1:
            raise ValueError("la cobertura debe estar entre 0 y 1")

    def vigente_en(self, anio: int) -> bool:
        return self.anio_inicio <= anio <= self.anio_fin


@dataclass
class PrecioEfectivo:
    anio: int
    eur_mwh: float
    cubierto: float          # fracción bajo contrato ese año
    precio_mercado: float
    tipo: str = ""

    @property
    def ahorro_frente_a_mercado(self) -> float:
        """Lo que aporta el contrato ese año, por MWh.

        En una venta, positivo significa que el PPA paga más que el mercado. En una
        compra, positivo significa que sale más barato que comprar a mercado.
        """
        if self.tipo == "compra":
            return self.precio_mercado - self.eur_mwh
        return self.eur_mwh - self.precio_mercado


def precio_efectivo(anio: int, precio_mercado: float, contratos: list[PPA]) -> PrecioEfectivo:
    """El precio real de ese año, mezclando lo contratado con lo expuesto a mercado."""
    vigentes = [c for c in contratos if c.vigente_en(anio)]

    tipos = {c.tipo for c in vigentes}
    if len(tipos) > 1:
        raise ValueError(
            "no se pueden mezclar PPA de distinto tipo (compra y venta) en el mismo "
            "cálculo: son dos lados distintos del negocio"
        )

    cubierto = sum(c.cobertura for c in vigentes)
    if cubierto > 1.0000001:
        raise ValueError(
            f"la cobertura suma {cubierto:.0%} en {anio}: no se puede contratar más "
            f"energía de la que hay"
        )

    contratado = sum(c.cobertura * c.precio_eur_mwh for c in vigentes)
    expuesto = (1 - cubierto) * precio_mercado

    return PrecioEfectivo(
        anio=anio,
        eur_mwh=contratado + expuesto,
        cubierto=cubierto,
        precio_mercado=precio_mercado,
        tipo=next(iter(tipos)) if tipos else "",
    )
