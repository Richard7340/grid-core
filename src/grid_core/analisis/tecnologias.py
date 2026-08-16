"""Reglas de implantación por tecnología.

Lo que cambia al buscar un nudo según lo que se quiera poner: cuánto suelo hace falta por
MW, hasta dónde compensa alejarse de la subestación, a qué tensión se conecta y qué
capacidad del nudo hay que mirar. Un BESS cabe en dos hectáreas y no se aleja; un parque
eólico ocupa poco suelo pero necesita mucha superficie de implantación y puede permitirse
kilómetros de línea.

**Estos números son parámetros, no verdades.** Son órdenes de magnitud de uso común en el
sector, puestos aquí para que el sistema funcione desde el primer día, y están para
ajustarse con la experiencia real de cada proyecto. Cada uno lleva de dónde sale. Añadir
una tecnología o afinar un ratio es tocar esta tabla, no el motor.

Lo que NO hay aquí y no se va a inventar: precios de equipos, de BOS ni de terreno. Esos
datos vienen de proveedores reales y de la experiencia de quien desarrolla; una cifra
plausible metida aquí acabaría en un modelo financiero como si fuera un dato.
"""

from dataclasses import dataclass, field

# Escalones de tensión de conexión según la potencia de la planta. El salto de tensión
# determina el coste de la subestación de evacuación y el tipo de posición que hace falta.
ESCALONES_TENSION = (
    (5.0, 20.0),      # hasta 5 MW: media tensión de distribución
    (20.0, 45.0),
    (100.0, 132.0),
    (400.0, 220.0),   # a partir de 100 MW, red de transporte
)
TENSION_MAXIMA = 400.0

# Las que bloquean cualquier implantación, sea cual sea la tecnología.
BLOQUEANTES_COMUNES = (
    "red_natura_2000",
    "espacios_naturales_protegidos",
    "montes_utilidad_publica",
    "dominio_publico_hidraulico",
)


@dataclass
class Tecnologia:
    nombre: str
    # Superficie de implantación por MW. Incluye separaciones y viales, no solo el equipo.
    ha_por_mw: float
    # Hasta dónde tiene sentido buscar suelo desde el punto de conexión. Más allá, la
    # línea de evacuación se come la rentabilidad.
    radio_max_m: int
    # Qué capacidad del nudo hay que mirar: generación, demanda o almacenamiento. REE
    # publica el margen de almacenamiento aparte, con criterio propio.
    servicio: str
    fuente: str
    bloqueantes: tuple[str, ...] = BLOQUEANTES_COMUNES
    # Lo que ninguna capa de restricciones contesta y hay que comprobar aparte.
    requisitos_propios: tuple[str, ...] = ()
    condicionantes: tuple[str, ...] = field(default_factory=tuple)


TECNOLOGIAS: dict[str, Tecnologia] = {
    "FV": Tecnologia(
        nombre="Fotovoltaica",
        ha_por_mw=1.5,
        radio_max_m=10_000,
        servicio="gen",
        fuente="Orden de magnitud habitual en plantas en suelo (1,2-2 ha/MWp según "
               "seguidor o estructura fija). AJUSTAR con proyectos reales.",
        condicionantes=("zonas_inundables", "vias_pecuarias", "patrimonio_cultural"),
    ),
    "EOL": Tecnologia(
        nombre="Eólica",
        ha_por_mw=0.3,
        radio_max_m=20_000,
        servicio="gen",
        fuente="Ocupación DIRECTA de aerogenerador, viales y plataformas. La superficie "
               "del poligonal es mucho mayor por las separaciones entre máquinas. "
               "AJUSTAR con proyectos reales.",
        # El viento no lo dice ninguna capa de restricciones, y sin recurso no hay proyecto.
        requisitos_propios=("recurso_eolico", "distancia_a_nucleos"),
        condicionantes=("patrimonio_cultural", "servidumbres_aeronauticas", "avifauna"),
    ),
    "BESS": Tecnologia(
        nombre="Almacenamiento en baterías",
        ha_por_mw=0.25,
        radio_max_m=3_000,
        servicio="almacenamiento",
        fuente="Contenedores, transformación y viales de un BESS en superficie. "
               "AJUSTAR con proyectos reales.",
        condicionantes=("zonas_inundables", "planeamiento_urbanistico"),
    ),
    "DC": Tecnologia(
        nombre="Centro de datos",
        ha_por_mw=0.1,
        radio_max_m=5_000,
        servicio="dem",  # consume, no genera: se mira la capacidad de DEMANDA del nudo
        fuente="Superficie de edificio y refrigeración por MW de TI. Muy variable según "
               "diseño y densidad. AJUSTAR con proyectos reales.",
        requisitos_propios=("fibra_optica", "agua_o_refrigeracion", "suelo_urbanizable"),
        condicionantes=("planeamiento_urbanistico", "zonas_inundables"),
    ),
    "H2": Tecnologia(
        nombre="Hidrógeno verde",
        ha_por_mw=0.4,
        radio_max_m=5_000,
        servicio="dem",  # el electrolizador consume de la red
        fuente="Electrolizador, compresión, almacenamiento y balance de planta. "
               "AJUSTAR con proyectos reales.",
        # Sin agua no hay electrólisis, y eso no lo contesta ninguna capa de restricciones.
        requisitos_propios=("suministro_de_agua", "salida_del_hidrogeno"),
        condicionantes=("zonas_inundables", "planeamiento_urbanistico", "seguridad_industrial"),
    ),
}


def superficie_necesaria_ha(tecnologia: str, potencia_mw: float) -> float:
    """Hectáreas que hay que encontrar libres para esa potencia."""
    return TECNOLOGIAS[tecnologia].ha_por_mw * potencia_mw


def tension_de_conexion(potencia_mw: float) -> float:
    """A qué tensión se conecta una planta de esa potencia, en kV."""
    for limite, tension in ESCALONES_TENSION:
        if potencia_mw <= limite:
            return tension
    return TENSION_MAXIMA
