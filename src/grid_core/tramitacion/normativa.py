"""El catálogo normativo: de dónde sale cada requisito que exige el sistema.

Un requisito sin norma detrás es una opinión. Y este sistema va a decirle a alguien qué
tiene que presentar y cuánto va a tardar, así que cada exigencia tiene que poder
rastrearse hasta su norma y su BOE.

Hay una razón práctica además de la honestidad: la regulación del sector cambia. Con las
normas catalogadas, cuando salga una modificación se ve exactamente qué requisitos toca,
en lugar de tener que revisar el sistema entero a mano.

Todos los identificadores están verificados contra el BOE leyendo el título real de cada
norma, no citados de memoria.
"""

from dataclasses import dataclass

BOE_TEXTO = "https://www.boe.es/buscar/act.php?id={boe_id}"


@dataclass
class Norma:
    clave: str
    titulo: str
    boe_id: str
    fecha: str
    vigente: bool = True
    sustituida_por: str | None = None


NORMAS: dict[str, Norma] = {
    "ley_24_2013": Norma(
        "ley_24_2013", "Ley 24/2013, de 26 de diciembre, del Sector Eléctrico",
        "BOE-A-2013-13645", "2013-12-26",
    ),
    "rd_1955_2000": Norma(
        "rd_1955_2000",
        "Real Decreto 1955/2000, de 1 de diciembre, por el que se regulan las actividades "
        "de transporte, distribución, comercialización, suministro y procedimientos de "
        "autorización de instalaciones de energía eléctrica",
        "BOE-A-2000-24019", "2000-12-01",
    ),
    "rd_1183_2020": Norma(
        "rd_1183_2020",
        "Real Decreto 1183/2020, de 29 de diciembre, de acceso y conexión a las redes de "
        "transporte y distribución de energía eléctrica",
        "BOE-A-2020-17278", "2020-12-29",
    ),
    "rdl_23_2020": Norma(
        "rdl_23_2020",
        "Real Decreto-ley 23/2020, de 23 de junio, por el que se aprueban medidas en "
        "materia de energía y en otros ámbitos para la reactivación económica",
        "BOE-A-2020-6621", "2020-06-23",
    ),
    "ley_21_2013": Norma(
        "ley_21_2013", "Ley 21/2013, de 9 de diciembre, de evaluación ambiental",
        "BOE-A-2013-12913", "2013-12-09",
    ),
}

# Qué norma respalda cada requisito. Añadir un requisito obliga a decir de dónde sale.
FUENTE_DE_REQUISITO: dict[str, tuple[str, str]] = {
    "Solicitud de permiso de acceso y conexión al gestor de red": ("rd_1183_2020", "arts. 6 y ss."),
    "Aval o garantía económica ante el gestor": ("rd_1955_2000", "arts. 59 bis y 66 bis"),
    "Proyecto técnico firmado por técnico competente": ("rd_1955_2000", "art. 53"),
    "Autorización administrativa previa": ("ley_24_2013", "art. 53"),
    "Autorización administrativa de construcción": ("ley_24_2013", "art. 53"),
    "Acta de puesta en servicio": ("rd_1955_2000", "art. 132"),
    "Estudio de impacto ambiental y Declaración de Impacto Ambiental": ("ley_21_2013", "arts. 33 y ss."),
    "Tramitación ante la Administración General del Estado": ("ley_24_2013", "art. 3.13"),
}

SIN_NORMA_ESTATAL = (
    "Requisito de origen autonómico o municipal: su fuente depende de la comunidad y del "
    "ayuntamiento, y debe comprobarse en su normativa propia."
)


def norma_de(clave: str) -> Norma:
    return NORMAS[clave]


def url_boe(norma: Norma) -> str:
    """El texto consolidado, para que quien lea pueda comprobarlo en vez de fiarse."""
    return BOE_TEXTO.format(boe_id=norma.boe_id)


def requisitos_con_fuente(tecnologia: str, potencia_mw: float, tension_kv: float) -> list[dict]:
    """Los entregables del proyecto, cada uno con la norma que lo exige.

    Lo que no tiene norma estatal detrás se marca como tal en vez de inventarle una: hay
    requisitos que nacen de ordenanzas municipales o de normativa autonómica, y decir cuál
    exigiría conocer las diecisiete comunidades y los ocho mil ayuntamientos.
    """
    from grid_core.tramitacion.hitos import entregables_de

    salida = []
    for requisito in entregables_de(tecnologia, potencia_mw, tension_kv):
        clave_norma, articulo = FUENTE_DE_REQUISITO.get(requisito, (None, ""))
        if clave_norma:
            norma = NORMAS[clave_norma]
            salida.append({
                "requisito": requisito,
                "norma": norma.titulo,
                "articulo": articulo,
                "boe": url_boe(norma),
                "vigente": norma.vigente,
            })
        else:
            salida.append({
                "requisito": requisito,
                "norma": SIN_NORMA_ESTATAL,
                "articulo": "",
                "boe": "",
                "vigente": True,
            })
    return salida
