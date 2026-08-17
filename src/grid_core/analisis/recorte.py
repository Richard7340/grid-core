"""Comprobar que las superficies medidas caben en el anillo que se está evaluando.

Nace de un error real: el WFS del SIU devuelve los polígonos municipales COMPLETOS que
tocan el recuadro de consulta, no la parte que cae dentro. Sumar sus áreas daba 84.642 ha
para un anillo de 5 km que solo tiene 7.853, diez veces más suelo del que existe. Un
sistema que devuelva eso está diciendo que cabe diez veces más proyecto del que cabe.

Lo bueno es que la superficie de un anillo se conoce de antemano: π·r². Así que sirve de
comprobación automática, igual que el total declarado del Excel destapó el CAPEX inflado.
"""

# Margen para el error numérico de las intersecciones de PostGIS. Generoso para el
# redondeo, ridículo comparado con el 1000% del error que motiva el módulo.
TOLERANCIA = 0.02


def cuadra_con_el_anillo(por_clase: dict[str, float], anillo_ha: float) -> bool:
    """¿La suma de las clases cabe en el anillo?"""
    return sum(por_clase.values()) <= anillo_ha * (1 + TOLERANCIA)


def reparte_por_clase(por_clase: dict[str, float], anillo_ha: float) -> dict[str, float]:
    """Las clases más lo que quede sin clasificar.

    Lo no cubierto por ninguna clase no es admisible ni inadmisible: es desconocido, y
    tiene que verse. Repartirlo entre las clases conocidas sería inventar clasificación.
    """
    if not cuadra_con_el_anillo(por_clase, anillo_ha):
        raise ValueError(
            f"las clases suman {sum(por_clase.values()):,.0f} ha y el anillo solo tiene "
            f"{anillo_ha:,.0f}: las geometrías no están recortadas contra el anillo"
        )

    reparto = dict(por_clase)
    reparto["sin_clasificar"] = max(0.0, anillo_ha - sum(por_clase.values()))
    return reparto
