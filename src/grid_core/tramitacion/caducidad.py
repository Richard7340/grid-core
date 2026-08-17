"""Caducidad de los permisos de acceso, según el RDL 23/2020.

Un nudo cuya capacidad está ocupada por permisos a punto de caducar no vale lo mismo que
uno con permisos recién otorgados: si el titular incumple un hito, la capacidad se libera
automáticamente y vuelve al mercado. Eso cambia la valoración de un nudo más que casi
cualquier otra cosa, y no lo dice ningún fichero de capacidad.

⚠️ Los ficheros publican **agregados por nudo**, no permisos individuales con su fecha. Así
que este módulo calcula el calendario de un permiso cuya fecha se conozca; no adivina la
de los que hay detrás de un nudo. Inventar esa fecha sería fabricar una valoración.
"""

from datetime import date

FUENTE_HITOS = (
    "Artículo 1 del Real Decreto-ley 23/2020, de 23 de junio (BOE-A-2020-6621). El "
    "incumplimiento de un hito supone la caducidad AUTOMÁTICA del permiso y la ejecución "
    "inmediata de las garantías económicas presentadas."
)

# Fecha desde la que corren los plazos de los permisos anteriores a la norma.
ENTRADA_EN_VIGOR = date(2020, 6, 25)
INICIO_LEY_SECTOR = date(2013, 12, 28)
CORTE_COHORTES = date(2017, 12, 31)

# Meses desde el cómputo hasta cada hito, por cohorte de permiso.
HITOS = {
    # Permisos entre 28-12-2013 y 31-12-2017: plazos más exigentes.
    "antiguos": {
        "solicitud_autorizacion_previa": 3,
        "declaracion_impacto_ambiental": 27,
        "autorizacion_previa": 30,
        "autorizacion_construccion": 33,
        "autorizacion_explotacion": 60,
    },
    # Posteriores al 31-12-2017, y los otorgados tras la norma.
    "recientes": {
        "solicitud_autorizacion_previa": 6,
        "declaracion_impacto_ambiental": 31,
        "autorizacion_previa": 34,
        "autorizacion_construccion": 37,
        "autorizacion_explotacion": 60,
    },
}

MESES_AVISO = 6  # margen a partir del cual el riesgo se considera alto


def hitos_de(otorgado: date) -> dict[str, int]:
    """Los hitos que aplican a un permiso según cuándo se obtuvo.

    Los anteriores a la Ley 24/2013 no llevan estos hitos: se rigen por su disposición
    transitoria octava, así que se devuelve vacío en vez de aplicarles algo que no les toca.
    """
    if otorgado < INICIO_LEY_SECTOR:
        return {}
    if otorgado <= CORTE_COHORTES:
        return dict(HITOS["antiguos"])
    return dict(HITOS["recientes"])


def _inicio_computo(otorgado: date) -> date:
    """Desde cuándo corren los plazos: la norma para los anteriores, el permiso para los
    posteriores."""
    return ENTRADA_EN_VIGOR if otorgado < ENTRADA_EN_VIGOR else otorgado


def _suma_meses(desde: date, meses: int) -> date:
    anio = desde.year + (desde.month - 1 + meses) // 12
    mes = (desde.month - 1 + meses) % 12 + 1
    dia = min(desde.day, [31, 29 if anio % 4 == 0 else 28, 31, 30, 31, 30,
                          31, 31, 30, 31, 30, 31][mes - 1])
    return date(anio, mes, dia)


def calendario(otorgado: date) -> dict[str, date]:
    """La fecha límite de cada hito para un permiso concreto."""
    inicio = _inicio_computo(otorgado)
    return {hito: _suma_meses(inicio, meses) for hito, meses in hitos_de(otorgado).items()}


def proximo_hito(otorgado: date, hoy: date) -> tuple[str | None, date | None]:
    """El primer hito que aún está por delante, o (None, None) si ya pasaron todos."""
    pendientes = [(h, f) for h, f in calendario(otorgado).items() if f >= hoy]
    if not pendientes:
        return (None, None)
    return min(pendientes, key=lambda x: x[1])


def riesgo_de_caducidad(otorgado: date | None, hoy: date) -> str:
    """'alto' si el próximo hito está encima, 'bajo' si queda margen, 'desconocido' sin fecha.

    Un riesgo alto no es malo para todos: para el titular es un problema, pero para quien
    busca nudo es una oportunidad, porque esa capacidad puede volver al mercado.
    """
    if otorgado is None:
        return "desconocido"

    hito, fecha = proximo_hito(otorgado, hoy)
    if hito is None:
        return "vencido"

    meses_restantes = (fecha.year - hoy.year) * 12 + (fecha.month - hoy.month)
    return "alto" if meses_restantes <= MESES_AVISO else "bajo"
