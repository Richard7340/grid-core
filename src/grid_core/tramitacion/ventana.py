"""Datar hacia atrás el permiso de acceso de un proyecto que sale en el boletín.

Nadie publica cuándo se concede un permiso de acceso. Pero el RDL 23/2020 obliga a
solicitar la autorización administrativa previa dentro de los meses siguientes, y esa
solicitud SÍ aparece en el boletín. De ahí se puede acotar hacia atrás.

Lo que sale es una VENTANA, nunca una fecha, y esa distinción gobierna el módulo entero:
un proyecto que sale a información pública en marzo de 2026 tiene su permiso de acceso en
algún punto entre septiembre de 2025 y marzo de 2026. Ni un día más preciso.

**Para qué NO sirve, y conviene decirlo dentro del propio dato:** para medir cuánto tarda
la distribuidora en resolver. El plazo corre desde que CONCEDEN el permiso, así que acota
la concesión y no la solicitud, y lo que tarda el gestor es justo lo que queda entre las
dos. Esa primera fecha no la publica nadie.

**Para qué sí sirve, y mucho:** para saber cuándo CADUCA. El mismo artículo da 60 meses
hasta la autorización de explotación, y el incumplimiento caduca el permiso de forma
automática. Datando el acceso se puede estimar qué capacidad va a volver al mercado y
cuándo. Eso no lo publica nadie y cambia el valor de un nudo.
"""

from dataclasses import dataclass
from datetime import date

from grid_core.tramitacion.caducidad import FUENTE_HITOS, HITOS

MESES_HASTA_EXPLOTACION = 60

AVISO = (
    "Es una VENTANA, no una fecha: el permiso de acceso está en algún punto del intervalo. "
    "Y la caducidad puede correrse: caben prórrogas, y el plazo se suspende cuando hay "
    "recursos judiciales de terceros. Antes de contar con la capacidad de un nudo por "
    "vencimiento ajeno, confírmese con el gestor de red."
)

NO_SIRVE_PARA = (
    "NO mide cuánto tarda la distribuidora: el plazo corre desde que se CONCEDE el "
    "permiso, así que acota la concesión, no la solicitud. Lo que tarda el gestor está "
    "entre esas dos fechas y no se publica."
)


def _sumar_meses(desde: date, meses: int) -> date:
    """Suma meses conservando el día, retrocediéndolo si el mes destino es más corto."""
    total = desde.month - 1 + meses
    ano = desde.year + total // 12
    mes = total % 12 + 1
    dia = desde.day
    while True:
        try:
            return date(ano, mes, dia)
        except ValueError:
            dia -= 1


@dataclass
class VentanaDeAcceso:
    """Cuándo pudo concederse el permiso, y cuándo vencería."""

    desde: date
    hasta: date
    incertidumbre_meses: int
    caducidad_desde: date
    caducidad_hasta: date
    estado: str  # vigente | en_riesgo | caducado
    fuente: str = FUENTE_HITOS
    aviso: str = AVISO
    no_sirve_para: str = NO_SIRVE_PARA

    @property
    def caducado_con_seguridad(self) -> bool:
        """Sólo cuando ha vencido incluso por el extremo más favorable de la ventana.

        Dar por caducado un permiso vivo mandaría a alguien a solicitar un nudo ocupado.
        """
        return self.estado == "caducado"


def ventana_de_acceso(
    solicitud_autorizacion: date,
    cohorte: str = "recientes",
    hoy: date | None = None,
) -> VentanaDeAcceso:
    """Acota el permiso de acceso a partir de la fecha en que el proyecto salió al boletín.

    `solicitud_autorizacion` es la fecha en que consta la solicitud de autorización
    administrativa previa (o su información pública, que va justo después). El margen
    depende de la cohorte: 3 meses para los permisos de 2013-2017 y 6 para los posteriores.
    """
    margen = HITOS[cohorte]["solicitud_autorizacion_previa"]

    desde = _sumar_meses(solicitud_autorizacion, -margen)
    hasta = solicitud_autorizacion

    # La incertidumbre no se estrecha al proyectar a cinco años: se arrastra entera.
    caducidad_desde = _sumar_meses(desde, MESES_HASTA_EXPLOTACION)
    caducidad_hasta = _sumar_meses(hasta, MESES_HASTA_EXPLOTACION)

    referencia = hoy or date.today()
    if referencia > caducidad_hasta:
        estado = "caducado"
    elif referencia >= caducidad_desde:
        estado = "en_riesgo"
    else:
        estado = "vigente"

    return VentanaDeAcceso(
        desde=desde,
        hasta=hasta,
        incertidumbre_meses=margen,
        caducidad_desde=caducidad_desde,
        caducidad_hasta=caducidad_hasta,
        estado=estado,
    )
