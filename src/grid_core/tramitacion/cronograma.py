"""El cronograma de desarrollo: las fases en orden, con sus dependencias.

Los hitos del RDL 23/2020 no son una lista suelta: van encadenados. No se pide la
autorización de construcción sin tener la previa, ni esta sin la declaración de impacto
ambiental cuando el proyecto la necesita.

Eso convierte los plazos en un camino crítico. Si la DIA se retrasa seis meses, todo lo
que va detrás se mueve con ella, y la fecha de conexión también. Es lo que permite decirle
a alguien cuándo va a conectar de verdad y no cuándo le gustaría.

⚠️ **Estas fechas son LÍMITES, no previsiones.** El RDL 23/2020 fija cuándo caduca el
permiso si no se ha cumplido un hito, no cuánto se tarda normalmente en cumplirlo. Por eso
un proyecto de 5 MW y uno de 100 MW devuelven la misma fecha de explotación: la ley les da
el mismo tope de cinco años, aunque el pequeño se haga mucho antes.

Sirven para saber **cuándo se pierde el permiso**, que es una información valiosísima y que
nadie más da. Para saber cuánto se tarda de verdad hacen falta plazos medidos sobre
proyectos reales, que es lo que reunirá el registro de boletines autonómicos.
"""

from dataclasses import dataclass
from datetime import date

from grid_core.tramitacion.caducidad import _suma_meses, hitos_de
from grid_core.tramitacion.hitos import UMBRAL_AMBIENTAL_MW

FUENTE_LEGAL = "RDL 23/2020 (BOE-A-2020-6621), art. 1"


@dataclass
class Fase:
    clave: str
    nombre: str
    hito_legal: str | None   # el hito del RDL al que corresponde, si lo hay
    depende_de: str | None
    solo_si_evaluacion_ambiental: bool = False


FASES_DESARROLLO: list[Fase] = [
    Fase("solicitud_acceso", "Solicitud de permiso de acceso y conexión", None, None),
    Fase("solicitud_aap", "Solicitud de autorización administrativa previa",
         "solicitud_autorizacion_previa", "solicitud_acceso"),
    Fase("informacion_publica", "Información pública del proyecto", None, "solicitud_aap"),
    Fase("declaracion_impacto", "Declaración de impacto ambiental favorable",
         "declaracion_impacto_ambiental", "informacion_publica",
         solo_si_evaluacion_ambiental=True),
    Fase("autorizacion_previa", "Autorización administrativa previa",
         "autorizacion_previa", "solicitud_aap"),
    Fase("autorizacion_construccion", "Autorización administrativa de construcción",
         "autorizacion_construccion", "autorizacion_previa"),
    Fase("autorizacion_explotacion", "Autorización de explotación definitiva",
         "autorizacion_explotacion", "autorizacion_construccion"),
]


def _aplica(fase: Fase, potencia_mw: float) -> bool:
    if fase.solo_si_evaluacion_ambiental:
        return potencia_mw >= UMBRAL_AMBIENTAL_MW
    return True


def cronograma_de(
    otorgado: date, tecnologia: str, potencia_mw: float, retraso_meses: int = 0
) -> list[dict]:
    """Las fases con su fecha límite, encadenadas desde el permiso de acceso.

    `retraso_meses` desplaza las fases posteriores a la evaluación ambiental, que es donde
    de verdad se atascan los proyectos.
    """
    hitos = hitos_de(otorgado)
    cronograma = []

    for fase in FASES_DESARROLLO:
        if not _aplica(fase, potencia_mw):
            continue

        if fase.hito_legal and fase.hito_legal in hitos:
            meses = hitos[fase.hito_legal]
            fuente = FUENTE_LEGAL
        else:
            # Fases sin plazo legal propio: se sitúan junto a la que las precede.
            meses = 0
            fuente = "Secuencia del procedimiento; sin plazo legal propio en el RDL 23/2020"

        # El retraso solo afecta a lo que va después de la evaluación ambiental.
        indice_dia = [f.clave for f in FASES_DESARROLLO].index("declaracion_impacto")
        posterior = FASES_DESARROLLO.index(fase) >= indice_dia
        meses_totales = meses + (retraso_meses if posterior and meses else 0)

        cronograma.append({
            "fase": fase.clave,
            "nombre": fase.nombre,
            "fecha_limite": _suma_meses(otorgado, meses_totales),
            "meses_desde_permiso": meses_totales,
            "depende_de": fase.depende_de,
            "fuente": fuente,
        })

    return sorted(cronograma, key=lambda f: f["fecha_limite"])


def fecha_limite_cod(
    otorgado: date, tecnologia: str, potencia_mw: float, retraso_meses: int = 0
) -> date:
    """La fecha TOPE para entrar en servicio sin perder el permiso.

    No es una previsión de cuándo estará listo: es el día en que el permiso caduca si no lo
    está. Confundir una cosa con la otra haría que alguien planificara su financiación con
    la fecha equivocada.
    """
    crono = cronograma_de(otorgado, tecnologia, potencia_mw, retraso_meses)
    return max(f["fecha_limite"] for f in crono)


def camino_critico(tecnologia: str, potencia_mw: float) -> list[str]:
    """Las fases que, si se retrasan, mueven la fecha de conexión."""
    return [
        f.clave for f in FASES_DESARROLLO
        if _aplica(f, potencia_mw) and f.hito_legal
    ]


# Nombre anterior, mantenido para no romper lo que ya lo llamaba. La palabra "estimada"
# inducía a error: no es una estimación, es un tope legal.
fecha_estimada_cod = fecha_limite_cod
