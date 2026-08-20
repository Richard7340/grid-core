"""El ciclo del servicio de la CNMC: datar, cargar y contrastar.

Cubre las tres distribuidoras que no publican dato accesible (i-DE, Viesgo, E-Redes) y
sirve además de validación cruzada de lo que ya tenemos de las que sí publican.

El servicio no dice de qué periodo son sus datos, así que se data comparando con
e-distribución, que sí publica fecha: el mes que coincida con mayor acuerdo es el suyo.
Esa misma fecha vale para el resto de gestores, porque el servicio entero es una sola
foto tomada a la vez.
"""

import json
from dataclasses import dataclass, field

from grid_core.analisis.validacion_cruzada import contrastar, datar_cnmc
from grid_core.ingesta.cnmc import (
    GESTORES_SIN_WEB, SERVICIOS, descargar_gestor, filas_a_texto,
)
from grid_core.ingesta.descarga import huella
from grid_core.ingesta.registro import anotar_carga
from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio
from grid_core.ingesta.reconciliacion import reconciliar_en_cascada
from grid_core.repositorio import (
    PeriodoYaCargado,
    guardar_capacidad,
    guardar_subestaciones,
)

FUENTE_QUE_DATA = "R1-299"  # e-distribución: la única que publica fecha en su fichero


@dataclass
class ResumenCNMC:
    gestor: str
    periodo: str | None = None
    estado: str = "ok"
    cargadas: int = 0
    comparados: int = 0
    # None cuando el contraste no concluye: ver `Contraste.acuerdo`. Un cero por defecto
    # se leería como «no cuadra nada», que es lo contrario de «no se ha podido comprobar».
    acuerdo: float | None = None
    veredicto: str = ""
    por_metodo: dict[str, int] = field(default_factory=dict)
    """Desglose de `Reconciliacion.por_metodo`: por qué vía emparejó cada subestación
    (id, código, posición o nombre). Vacío si `solo_validar=True`, porque entonces no
    se reconcilia nada."""


def guardar_gestor_cnmc(
    conn, filas_crudas: list[dict], gestor: str, periodo: str, servicio: str,
    resumen=None,
) -> int:
    """Mete en la base lo que el servicio de la CNMC devuelve de un gestor.

    Separado de la descarga porque son dos cosas distintas, y porque asi se puede
    comprobar sin salir a la red.

    Deja constancia de algo que no se puede callar: **el periodo es inferido**. El
    servicio de la CNMC no publica de que mes son sus datos, no hay campo ni tabla de
    fecha, asi que se deduce comparando con una distribuidora que si fecha sus ficheros.
    Es legitimo, pero un dato fechado por deduccion no vale lo mismo que uno fechado por
    su proveedor, y en la base los dos se ven identicos si nadie lo escribe.
    """
    filas = filas_a_texto(filas_crudas)
    lote = filas_a_dominio(
        filas, MAPEOS[("CNMC", servicio)], periodo=periodo, servicio=servicio
    )
    reconciliado = reconciliar_en_cascada(conn, lote.subestaciones, lote.capacidades)

    carga_id = anotar_carga(
        conn, fuente=gestor, periodo=periodo, servicio=servicio,
        fichero=f"cnmc/{SERVICIOS[servicio]}/{gestor}",
        sha256=huella(json.dumps(filas_crudas, sort_keys=True).encode()),
        filas=len(reconciliado.capacidades), estado="en_curso",
        incidencias=[
            "periodo INFERIDO por comparacion: el servicio de la CNMC no publica fecha"
        ],
    )

    guardar_subestaciones(conn, reconciliado.subestaciones, carga_id=carga_id)
    guardar_capacidad(conn, reconciliado.capacidades, carga_id=carga_id)

    anotar_carga(
        conn, fuente=gestor, periodo=periodo, servicio=servicio,
        fichero=f"cnmc/{SERVICIOS[servicio]}/{gestor}",
        sha256=huella(json.dumps(filas_crudas, sort_keys=True).encode()),
        filas=len(reconciliado.capacidades), estado="ok",
        incidencias=[
            "periodo INFERIDO por comparacion: el servicio de la CNMC no publica fecha"
        ],
    )

    if resumen is not None:
        resumen.por_metodo = reconciliado.por_metodo
    return len(reconciliado.capacidades)


def procesar_cnmc(
    conn, gestor: str | None = None, solo_validar: bool = False, servicio: str = "gen",
    periodo: str | None = None,
) -> list[ResumenCNMC]:
    """Data, carga (salvo que se pida solo validar) y contrasta uno o varios gestores."""
    gestores = [gestor] if gestor else sorted(GESTORES_SIN_WEB)

    # El servicio no dice de qué mes es su dato: se data comparándolo con una
    # distribuidora que sí publica fecha. Si viene dado, nos fiamos del que nos den.
    if periodo is None:
        filas_referencia = descargar_gestor(FUENTE_QUE_DATA, servicio)
        periodo, _ = datar_cnmc(conn, filas_referencia, FUENTE_QUE_DATA, servicio)

    resumenes = []
    for codigo in gestores:
        resumen = ResumenCNMC(gestor=codigo)
        if periodo is None:
            resumen.estado = "no_se_pudo_datar"
            resumenes.append(resumen)
            continue
        resumen.periodo = periodo

        filas_crudas = descargar_gestor(codigo, servicio)

        if not solo_validar:
            try:
                resumen.cargadas = guardar_gestor_cnmc(
                    conn, filas_crudas=filas_crudas, gestor=codigo,
                    periodo=periodo, servicio=servicio, resumen=resumen,
                )
            except PeriodoYaCargado:
                # El cron llama al ciclo varios días del mes: repetir es normal y no
                # puede reventar. El histórico sigue protegido.
                #
                # Pero NO se sale de aquí: antes se hacía `continue` y con ello se
                # saltaba el contraste, así que un dato solo se verificaba contra la
                # fuente la primera vez y nunca más. Un dato que no se vuelve a mirar es
                # un dato del que se deja de saber si sigue siendo cierto.
                resumen.estado = "ya_cargado"

        contraste = contrastar(conn, filas_crudas, codigo, periodo, servicio)
        resumen.comparados = contraste.comparados
        resumen.acuerdo = contraste.acuerdo
        resumen.veredicto = contraste.veredicto
        resumenes.append(resumen)

    return resumenes
