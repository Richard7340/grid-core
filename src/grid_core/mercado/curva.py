"""Del precio medido a la proyección, sin confundir una cosa con la otra.

La curva de precio es la variable que más mueve una TIR. Se puede tener la red perfecta,
las capas perfectas y el CAPEX exacto, y si la curva es un invento el resultado es humo
con buena pinta. Aquí se separan tres cosas:

- **medido**: lo que OMIE publicó. Un hecho.
- **capturado**: lo que cobra de verdad cada tecnología según cuándo produce. Se calcula
  del anterior, así que sigue siendo un hecho.
- **proyectado**: lo que creemos que pasará. Una hipótesis nuestra, y lo dice.

El factor de captura importa más de lo que parece. Una fotovoltaica produce a mediodía,
justo cuando toda la demás fotovoltaica también produce y el precio se hunde; cobra por
tanto menos que la media del mercado. Usar la media en su modelo le infla los ingresos
año tras año. Un BESS es el caso contrario: gana con la diferencia entre horas.
"""

from dataclasses import dataclass

# Con menos de esto no hay base para decir nada de los años siguientes.
DIAS_MINIMOS = 90
# A partir de aquí, cualquier proyección es más hipótesis que cálculo.
ANIOS_SIN_CERTEZA = 10


@dataclass
class Escenario:
    """Una hipótesis de evolución, con su método a la vista."""

    nombre: str
    crecimiento_anual: float
    metodo: str
    base_dias: int

    def aviso_incertidumbre(self, anios: int) -> str | None:
        """El texto que debe acompañar a la proyección. None si es corta."""
        if anios <= ANIOS_SIN_CERTEZA:
            return None
        return (
            f"Proyección a {anios} años calculada sobre {self.base_dias} días de mercado. "
            f"No es una previsión: es una hipótesis para poder comparar oportunidades "
            f"entre sí. Nadie acierta el precio de la electricidad a {anios} años."
        )


def factor_de_captura(precios: list[float], perfil: list[float]) -> float:
    """Cuánto cobra una tecnología frente a la media del mercado.

    1,0 significa que cobra la media. Menos de 1 es lo normal en fotovoltaica: produce
    cuando el precio está bajo. El perfil es cuánto produce (o consume) en cada periodo.
    """
    if not precios or not perfil or len(precios) != len(perfil):
        raise ValueError("precios y perfil deben tener la misma longitud y no estar vacíos")

    produccion = sum(perfil)
    if produccion == 0:
        raise ValueError("el perfil no produce nada")

    ingreso = sum(p * q for p, q in zip(precios, perfil))
    media = sum(precios) / len(precios)
    return (ingreso / produccion) / media


def precio_capturado(media: float, factor: float) -> float:
    """El precio que de verdad cobra una tecnología."""
    return media * factor


def proyectar(precio_inicial: float, anios: int, escenario: Escenario) -> list[float]:
    """La curva año a año según una hipótesis declarada.

    Se niega a proyectar sin base suficiente: con unos pocos días de histórico no se
    puede decir nada de los años siguientes, y devolver un número igualmente sería lo
    peor que podría hacer este módulo.
    """
    if escenario.base_dias < DIAS_MINIMOS:
        raise ValueError(
            f"base insuficiente: {escenario.base_dias} días medidos, hacen falta al menos "
            f"{DIAS_MINIMOS} para proyectar"
        )

    return [precio_inicial * (1 + escenario.crecimiento_anual) ** anio for anio in range(anios)]
