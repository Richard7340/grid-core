"""Normativa autonómica: la que de verdad aplica a la mayoría de proyectos.

Por debajo de 50 MW y sin conectar a la red de transporte, quien autoriza es la comunidad
autónoma, con su propia ley, sus plazos y sus entregables. Un sistema que solo conozca la
normativa estatal se queda corto justo para el tamaño de proyecto más frecuente.

**Este catálogo nace casi vacío, y eso se dice.** Aplicar los plazos genéricos del Estado
a una comunidad cuya norma no conocemos sería dar una fecha inventada a alguien que va a
planificar con ella. Cada comunidad se irá cargando con sus normas y su boletín, igual que
la estatal, y hasta entonces el sistema responde que no lo sabe.
"""

COMUNIDADES = (
    "Andalucía", "Aragón", "Asturias", "Canarias", "Cantabria", "Castilla y León",
    "Castilla-La Mancha", "Cataluña", "Comunidad Valenciana", "Extremadura", "Galicia",
    "Islas Baleares", "La Rioja", "Madrid", "Murcia", "Navarra", "País Vasco",
)

UMBRAL_POTENCIA_ESTATAL_MW = 50.0
UMBRAL_TENSION_TRANSPORTE_KV = 220.0

AVISO_SIN_NORMATIVA = (
    "No hay normativa autonómica cargada para esta comunidad. Los plazos y entregables "
    "propios de su procedimiento pueden diferir de los estatales; consúltese su boletín "
    "oficial antes de planificar con estas fechas."
)

# Se rellena comunidad a comunidad, cada norma con su boletín, igual que la estatal.
# Formato: {"normas": [{"titulo": ..., "boletin": ..., "fecha": ..., "url": ...}],
#           "plazos": {tecnologia: meses}, "entregables": {tecnologia: (...)}}
NORMATIVA_AUTONOMICA: dict[str, dict] = {}


def competencia_autonomica(potencia_mw: float, tension_kv: float) -> bool:
    """¿Autoriza la comunidad autónoma, o el Estado?"""
    if potencia_mw > UMBRAL_POTENCIA_ESTATAL_MW:
        return False
    return tension_kv < UMBRAL_TENSION_TRANSPORTE_KV


def plazos_de(comunidad: str, tecnologia: str, potencia_mw: float) -> dict:
    """Plazos del procedimiento autonómico, si los tenemos.

    Devuelve `plazo_meses = None` cuando no hay normativa cargada, en vez de caer a los
    plazos estatales: una fecha inventada es peor que ninguna para quien planifica.
    """
    if comunidad not in COMUNIDADES:
        raise KeyError(f"comunidad desconocida: {comunidad}")

    ficha = NORMATIVA_AUTONOMICA.get(comunidad)
    if not ficha or tecnologia not in ficha.get("plazos", {}):
        return {
            "comunidad": comunidad,
            "origen": "sin_normativa_cargada",
            "plazo_meses": None,
            "normas": [],
            "aviso": AVISO_SIN_NORMATIVA,
        }

    return {
        "comunidad": comunidad,
        "origen": "normativa_autonomica",
        "plazo_meses": ficha["plazos"][tecnologia],
        "normas": ficha.get("normas", []),
        "aviso": "",
    }


def cobertura_normativa() -> dict[str, list[str]]:
    """De qué comunidades tenemos normativa y de cuáles no."""
    con = sorted(c for c in COMUNIDADES if NORMATIVA_AUTONOMICA.get(c, {}).get("normas"))
    return {
        "con_normativa": con,
        "sin_normativa": sorted(c for c in COMUNIDADES if c not in con),
    }
