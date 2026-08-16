"""Datos de coste para el modelo financiero.

Regla del esquema: ningún precio entra sin **fuente, fecha y fiabilidad**. Un precio sin
fecha es inservible a los seis meses, uno sin proveedor no se puede volver a pedir, y
confundir una estimación con una oferta firme hace que un modelo prometa lo que no tiene.

Aquí no se inventa ninguna cifra. Los datos base salen de modelos ya trabajados y
revisados, y las ofertas de proveedores entran según lleguen.
"""

from collections import defaultdict

# De lo más firme a lo más flojo. La diferencia importa al presentar a un tercero.
FIABILIDADES = ("oferta_firme", "oferta_indicativa", "historico_propio", "estimacion")

TOLERANCIA = 0.01  # 1%, para absorber redondeos del origen


def cuadra_con_el_total(sumado: float, declarado: float) -> bool:
    """¿La suma de las partidas coincide con el total que declara su fuente?

    Es la comprobación que destapó un error real: al leer el modelo BESS se arrastraron
    los honorarios del desarrollador, que vienen después del CAPEX en la misma hoja, y el
    total salió 1.438.965 EUR/MW en lugar de 838.000. Sin este contraste habría entrado
    en el sistema un CAPEX un 72% inflado, con pinta perfectamente normal.
    """
    if not declarado:
        return False
    return abs(sumado - declarado) / declarado <= TOLERANCIA


def resumen_capex(partidas: list[dict]) -> dict[str, float]:
    """CAPEX por familia, en euros por MW.

    Solo suma lo que está en EUR/MW: el OPEX viene en otras unidades y sumarlo con el
    CAPEX daría un número sin significado.
    """
    familias: dict[str, float] = defaultdict(float)
    for partida in partidas:
        if partida.get("unidad") != "EUR/MW":
            continue
        nota = partida.get("notas") or ""
        if nota.startswith("familia: "):
            familias[nota.removeprefix("familia: ")] += float(partida["importe"])
    return dict(familias)
