"""Coste de la infraestructura de evacuación: línea y posición de subestación.

Es lo que convierte la distancia al nudo en dinero, y lo que hace que un nudo con
capacidad a 12 km no sea la misma oportunidad que uno a 800 metros. Un desarrollador lo
tiene en la cabeza desde el primer minuto.

Los valores salen de la **Orden IET/2659/2015**, que aprueba las instalaciones tipo y los
valores unitarios de referencia que el regulador emplea para retribuir las inversiones en
la red de transporte. Es la referencia más defendible que existe públicamente.

⚠️ **Son valores de 2015.** Sirven para comparar oportunidades entre sí con un criterio
homogéneo y auditable, no como presupuesto. Quien tenga oferta real debe meterla, y el
sistema la preferirá.
"""

FUENTE_VUI = (
    "Orden IET/2659/2015, de 11 de diciembre (BOE-A-2015-13487), por la que se aprueban "
    "las instalaciones tipo y los valores unitarios de referencia de inversión para la "
    "red de transporte. VALORES DE 2015: referencia comparable, no presupuesto."
)

# Líneas aéreas de longitud >= 10 km, EUR/km. Simple circuito, que es lo habitual en una
# evacuación de planta.
LINEA_AEREA_EUR_KM = {
    400: 298_437,   # 400 kV dúplex simple circuito
    220: 266_617,   # 220 kV símplex simple circuito
}

# Líneas subterráneas de longitud >= 2,2 km, EUR/km. Simple circuito de aluminio de
# 2.000 mm², que es la opción más barata de las tabuladas.
LINEA_SUBTERRANEA_EUR_KM = {
    400: 1_496_871,
    220: 1_496_871,
}

# Posiciones de subestación, EUR/posición.
POSICION_CONVENCIONAL = {
    400: 1_043_909,   # 400 kV, 50 kA, todas las configuraciones
    220: 692_402,     # 220 kV, 40 kA, resto de configuraciones
}
POSICION_BLINDADA = {
    400: 2_512_565,   # 400 kV, 63 kA
    220: 1_023_124,   # 220 kV, 50 kA, en edificio
}


def _tabulada(tabla: dict, tension_kv: int, que: str) -> float:
    if tension_kv not in tabla:
        raise ValueError(
            f"no hay valor tabulado de {que} para {tension_kv} kV. La orden cubre la red "
            f"de transporte ({', '.join(str(t) for t in sorted(tabla))} kV); para "
            f"distribución hacen falta los valores de la Orden IET/2660/2015"
        )
    return tabla[tension_kv]


def coste_linea(km: float, tension_kv: int, soterrada: bool = False) -> float:
    """Coste de la línea de evacuación, en euros."""
    tabla = LINEA_SUBTERRANEA_EUR_KM if soterrada else LINEA_AEREA_EUR_KM
    return km * _tabulada(tabla, tension_kv, "línea")


def coste_posicion(tension_kv: int, blindada: bool = False) -> float:
    """Coste de la posición en la subestación de conexión, en euros."""
    tabla = POSICION_BLINDADA if blindada else POSICION_CONVENCIONAL
    return _tabulada(tabla, tension_kv, "posición")


def coste_evacuacion(
    km: float, tension_kv: int, soterrada: bool = False, blindada: bool = False
) -> float:
    """Lo que cuesta llegar hasta el nudo y entrar en él."""
    return coste_linea(km, tension_kv, soterrada) + coste_posicion(tension_kv, blindada)
