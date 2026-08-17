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

# Hasta dónde se ha comprobado cada norma. La diferencia importa: una ficha oficial de
# trámite es fuente autorizada, pero no es el texto del boletín, y puede estar desfasada
# respecto a una modificación posterior.
NIVELES_VERIFICACION = (
    "texto_boletin",        # leído el texto oficial consolidado
    "ficha_oficial",        # citado en una página oficial de la propia administración
    "fuente_secundaria",    # visto en otra parte, pendiente de confirmar
)

AVISO_VERIFICACION = {
    "texto_boletin": "",
    "ficha_oficial": (
        "Norma citada en la ficha oficial del trámite de la propia administración, pero "
        "NO leída en su boletín. Confírmese antes de planificar con estos plazos."
    ),
    "fuente_secundaria": (
        "Referencia obtenida de fuente secundaria y pendiente de confirmar en el boletín "
        "oficial. Úsese solo como indicio."
    ),
}

AVISO_SIN_NORMATIVA = (
    "No hay normativa autonómica cargada para esta comunidad. Los plazos y entregables "
    "propios de su procedimiento pueden diferir de los estatales; consúltese su boletín "
    "oficial antes de planificar con estas fechas."
)

# Se rellena comunidad a comunidad, cada norma con su boletín, igual que la estatal.
# Formato: {"normas": [{"titulo": ..., "boletin": ..., "fecha": ..., "url": ...}],
#           "plazos": {tecnologia: meses}, "entregables": {tecnologia: (...)}}
NORMATIVA_AUTONOMICA: dict[str, dict] = {
    # Localizadas a partir de las fichas oficiales de trámite de aragon.es, que las citan
    # como normativa aplicable. NO se ha leído su texto en el BOA: el nivel de
    # verificación lo dice, y el sistema lo arrastra hasta el informe.
    "Aragón": {
        "normas": [
            {
                "titulo": "Decreto-ley 2/2016, de 30 de agosto, del Gobierno de Aragón, de "
                          "medidas urgentes e impulso a la producción de energía eólica",
                "boletin": "BOA",
                "url": "https://www.aragon.es/tramitador/-/tramite/instalaciones-produccion-energia-electrica-partir-energia-eolica-autorizaciones-comunicaciones",
                "verificacion": "ficha_oficial",
                "objeto": "impulso de la producción eólica en Aragón",
            },
            {
                "titulo": "Ley 1/2021, de 11 de febrero, de simplificación administrativa",
                "boletin": "BOA",
                "url": "https://www.aragon.es/tramitador/-/tramite/instalaciones-produccion-energia-electrica-partir-energia-no-eolica-autorizaciones-comunicaciones",
                "verificacion": "ficha_oficial",
                "objeto": "aplicable a instalaciones no eólicas: fotovoltaica y almacenamiento",
            },
        ],
        # Plazos declarados en la ficha oficial del trámite, no en el texto de la norma.
        "plazos": {"FV": 3, "BESS": 3, "EOL": 6},
        "verificacion": "ficha_oficial",
    },
    # Normas candidatas identificadas en la página oficial de la Junta, sin leer el BOJA.
    # Sin plazos: la página no los especifica y no se inventan.
    "Andalucía": {
        "normas": [
            {
                "titulo": "Decreto-ley 2/2018, de 26 de junio, de simplificación de normas "
                          "en materia de energía y fomento de las renovables (modificado "
                          "por el Decreto-ley 3/2024, de 6 de febrero)",
                "boletin": "BOJA",
                "url": "https://www.juntadeandalucia.es/organismos/haciendayfinanciacioneuropea/areas/energia/renovables.html",
                "verificacion": "fuente_secundaria",
                "objeto": "simplificación y fomento de renovables en Andalucía",
            },
        ],
        "plazos": {},
        "verificacion": "fuente_secundaria",
    },
}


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

    verificacion = ficha.get("verificacion", "fuente_secundaria")
    return {
        "comunidad": comunidad,
        "origen": "normativa_autonomica",
        "plazo_meses": ficha["plazos"][tecnologia],
        "normas": ficha.get("normas", []),
        "verificacion": verificacion,
        "aviso": AVISO_VERIFICACION.get(verificacion, ""),
    }


def cobertura_normativa() -> dict[str, list[str]]:
    """De qué comunidades tenemos normativa y de cuáles no."""
    con = sorted(c for c in COMUNIDADES if NORMATIVA_AUTONOMICA.get(c, {}).get("normas"))
    return {
        "con_normativa": con,
        "sin_normativa": sorted(c for c in COMUNIDADES if c not in con),
    }
