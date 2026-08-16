"""Peajes de acceso a las redes de transporte y distribución.

Coste regulado que en algunas tecnologías pesa mucho. Un BESS paga peaje por **toda** la
energía que carga, y olvidarlo infla su rentabilidad de forma sistemática. También decide
cosas de diseño: conectarse en 220 kV en vez de en 45 kV cambia el peaje por MWh, y cargar
en periodo valle en vez de en punta lo cambia aún más.

Valores copiados de la tabla del BOE, no estimados.
"""

FUENTE_PEAJES = (
    "Resolución de 18 de diciembre de 2025 de la CNMC (BOE-A-2025-26348), por la que se "
    "establecen los valores de los peajes de acceso a las redes de transporte y "
    "distribución de electricidad de aplicación a partir del 1 de enero de 2026"
)

# Término de energía del peaje de transporte y distribución, en EUR/kWh, por periodo
# tarifario P1..P6. Tabla del BOE citado.
ENERGIA_EUR_KWH: dict[str, tuple[float, ...]] = {
    "2.0 TD": (0.033261, 0.016409, 0.000077),
    "3.0 TD": (0.027511, 0.012376, 0.004943, 0.002627, 0.000111, 0.000031),
    "6.1 TD": (0.026785, 0.012281, 0.005133, 0.002780, 0.000120, 0.000029),
    "6.2 TD": (0.014736, 0.007202, 0.002542, 0.001254, 0.000062, 0.000020),
    "6.3 TD": (0.011279, 0.005324, 0.001994, 0.000995, 0.000048, 0.000014),
    "6.4 TD": (0.008427, 0.003946, 0.001458, 0.000716, 0.000038, 0.000004),
}

GRUPOS = tuple(ENERGIA_EUR_KWH)

# A qué grupo tarifario corresponde cada tensión de conexión, según el escalón en kV.
ESCALONES = (
    (1.0, "2.0 TD"),
    (30.0, "3.0 TD"),
    (72.5, "6.1 TD"),
    (145.0, "6.2 TD"),
    (300.0, "6.3 TD"),
)
GRUPO_MAXIMO = "6.4 TD"


def grupo_por_tension(tension_kv: float) -> str:
    """El grupo tarifario que aplica a una conexión de esa tensión."""
    for limite, grupo in ESCALONES:
        if tension_kv <= limite:
            return grupo
    return GRUPO_MAXIMO


def peaje_energia(grupo: str, periodo: int) -> float:
    """EUR/kWh del término de energía, para ese grupo y periodo tarifario."""
    if grupo not in ENERGIA_EUR_KWH:
        raise ValueError(f"grupo tarifario desconocido: {grupo}")

    valores = ENERGIA_EUR_KWH[grupo]
    if not 1 <= periodo <= len(valores):
        raise ValueError(
            f"el grupo {grupo} tiene {len(valores)} periodos, no existe el {periodo}"
        )
    return valores[periodo - 1]


def coste_energia_anual(grupo: str, energia_mwh: float, periodo: int) -> float:
    """Lo que cuestan los peajes de esa energía al año, en euros."""
    return energia_mwh * 1000 * peaje_energia(grupo, periodo)
