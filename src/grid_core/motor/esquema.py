"""El catálogo de variables del motor, descrito para que lo pinte la plataforma.

La web no sabe qué variables hay: se las pregunta al motor. Así, al añadir una nueva, el
formulario aparece solo y nadie tiene que acordarse de tocar dos sitios.

De cada variable se describe más que su valor: qué significa en castellano llano, en qué
unidad va, qué rango es razonable, de dónde sale el valor base y **quién tiene que
aportarlo**. Esa última parte separa lo que el sistema sabe de lo que solo sabe el
promotor, y es lo que impide que un formulario venga relleno de números inventados.
"""

from dataclasses import dataclass

from grid_core.analisis.tecnologias import TECNOLOGIAS
from grid_core.motor.parametros import Parametros


@dataclass
class Variable:
    nombre: str
    etiqueta: str
    unidad: str
    grupo: str
    ayuda: str
    # "sistema" si tenemos el valor; "usuario" si depende del proyecto o del proveedor.
    quien_lo_aporta: str
    procedencia: str = ""
    minimo: float | None = None
    maximo: float | None = None


VARIABLES: list[Variable] = [
    # ── Implantación ────────────────────────────────────────────────────────
    Variable("ha_por_mw", "Suelo necesario por MW", "ha/MW", "implantacion",
             "Superficie de implantación que necesita la tecnología, incluidas "
             "separaciones y viales.", "sistema",
             "Catálogo de tecnologías de grid-core", 0.05, 5.0),
    Variable("radio_max_m", "Radio máximo de búsqueda", "m", "implantacion",
             "Hasta dónde tiene sentido buscar suelo desde el punto de conexión.",
             "sistema", "Catálogo de tecnologías de grid-core", 500, 30_000),
    Variable("holgura_suelo", "Holgura sobre el suelo mínimo", "veces", "implantacion",
             "Margen sobre la superficie estrictamente necesaria. Nunca cabe justo.",
             "sistema", "Criterio por defecto de grid-core", 1.0, 5.0),

    # ── Evacuación ──────────────────────────────────────────────────────────
    Variable("km_linea_max", "Longitud máxima de línea", "km", "evacuacion",
             "A partir de aquí, la línea de evacuación se come la rentabilidad.",
             "sistema", "Catálogo de tecnologías de grid-core", 0.5, 30.0),
    Variable("soterrada", "Línea soterrada", "sí/no", "evacuacion",
             "Soterrar multiplica por cinco el coste por kilómetro.", "sistema",
             "Orden IET/2659/2015, valores unitarios de referencia"),

    # ── Económicos ──────────────────────────────────────────────────────────
    Variable("capex_eur_mw", "CAPEX por MW", "EUR/MW", "economicos",
             "Coste de la instalación por MW, sin la evacuación. Depende de la "
             "tecnología, del tamaño y de si es greenfield o hibridación.", "usuario",
             "", 50_000, 3_000_000),
    Variable("opex_eur_mw_anio", "OPEX anual por MW", "EUR/MW/año", "economicos",
             "Operación y mantenimiento, seguros y gastos fijos anuales.", "usuario",
             "", 1_000, 100_000),
    Variable("precio_suelo_eur_ha", "Precio del suelo", "EUR/ha", "economicos",
             "Compra o capitalización del arrendamiento, según la zona.", "usuario",
             "", 1_000, 200_000),
    Variable("tir_minima", "TIR mínima exigida", "fracción", "economicos",
             "Por debajo de este umbral la oportunidad se marca como marginal, no se "
             "descarta: puede mejorar con el mercado o con otra oferta.", "sistema",
             "Criterio por defecto de grid-core", 0.0, 0.40),

    # ── Financiación y tiempo ───────────────────────────────────────────────
    Variable("prima_aval_anual", "Prima anual del aval", "fracción", "financiacion",
             "Coste anual de la garantía ante el gestor de red, sobre el importe "
             "avalado. Depende del avalista y del riesgo del promotor.", "usuario",
             "", 0.0, 0.10),
    Variable("degradacion_anual", "Degradación anual", "fracción", "implantacion",
             "Pérdida de rendimiento por año. En un BESS depende sobre todo de los "
             "ciclos; ajústala a la garantía de tu fabricante.", "sistema",
             "Garantías habituales de fabricante", 0.0, 0.10),
    Variable("capas_exigidas", "Capas que deben estar limpias", "lista", "restricciones",
             "Qué afecciones descartan un emplazamiento. Por defecto las bloqueantes de "
             "la tecnología; puedes añadir condicionantes o quitar las que no apliquen "
             "a tu caso.", "sistema", "Jerarquía de restricciones de grid-core"),
    Variable("distribuidoras", "Distribuidoras", "lista", "red",
             "Limitar la búsqueda a una o varias distribuidoras. Vacío es todas.",
             "sistema", "Red cargada en el sistema"),
    Variable("tension_min_kv", "Tensión mínima", "kV", "red",
             "Filtrar nudos por nivel de tensión. Afecta al peaje y al coste de la "
             "posición de conexión.", "usuario", "", 0.0, 400.0),
    Variable("tension_max_kv", "Tensión máxima", "kV", "red",
             "Filtrar nudos por nivel de tensión.", "usuario", "", 0.0, 400.0),
    Variable("anios_vida", "Vida útil del proyecto", "años", "financiacion",
             "Horizonte del modelo. Más allá del último año cotizado en el mercado de "
             "futuros, el precio es una hipótesis.", "sistema",
             "Práctica habitual del sector", 5, 40),
]

_POR_NOMBRE = {v.nombre: v for v in VARIABLES}


def esquema_de(tecnologia: str) -> list[dict]:
    """Las variables con el valor base de esa tecnología, listas para pintar."""
    if tecnologia not in TECNOLOGIAS:
        raise KeyError(f"tecnología desconocida: {tecnologia}")

    base = Parametros.base(tecnologia)
    return [
        {
            "nombre": v.nombre,
            "etiqueta": v.etiqueta,
            "unidad": v.unidad,
            "grupo": v.grupo,
            "ayuda": v.ayuda,
            "valor": getattr(base, v.nombre, None),
            "quien_lo_aporta": v.quien_lo_aporta,
            "procedencia": v.procedencia,
            "minimo": v.minimo,
            "maximo": v.maximo,
        }
        for v in VARIABLES
    ]


def variables_sin_valor_base(tecnologia: str) -> list[str]:
    """Lo que el usuario tiene que aportar para que el cálculo esté completo."""
    return [e["nombre"] for e in esquema_de(tecnologia) if e["valor"] is None]
