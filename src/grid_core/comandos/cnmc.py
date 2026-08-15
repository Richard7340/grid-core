"""El ciclo del servicio de la CNMC: datar, cargar y contrastar.

Cubre las tres distribuidoras que no publican dato accesible (i-DE, Viesgo, E-Redes) y
sirve además de validación cruzada de lo que ya tenemos de las que sí publican.

El servicio no dice de qué periodo son sus datos, así que se data comparando con
e-distribución, que sí publica fecha: el mes que coincida con mayor acuerdo es el suyo.
Esa misma fecha vale para el resto de gestores, porque el servicio entero es una sola
foto tomada a la vez.
"""

from dataclasses import dataclass, field

from grid_core.analisis.validacion_cruzada import contrastar, datar_cnmc
from grid_core.ingesta.cnmc import GESTORES_SIN_WEB, descargar_gestor, filas_a_texto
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
    acuerdo: float = 0.0
    por_metodo: dict[str, int] = field(default_factory=dict)
    """Desglose de `Reconciliacion.por_metodo`: por qué vía emparejó cada subestación
    (id, código, posición o nombre). Vacío si `solo_validar=True`, porque entonces no
    se reconcilia nada."""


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
            filas = filas_a_texto(filas_crudas)
            lote = filas_a_dominio(
                filas, MAPEOS[("CNMC", servicio)], periodo=periodo, servicio=servicio
            )
            reconciliado = reconciliar_en_cascada(conn, lote.subestaciones, lote.capacidades)
            guardar_subestaciones(conn, reconciliado.subestaciones)
            try:
                guardar_capacidad(conn, reconciliado.capacidades)
            except PeriodoYaCargado:
                # El cron llama al ciclo varios días del mes: repetir es normal
                # y no puede reventar. El histórico sigue protegido.
                resumen.estado = "ya_cargado"
                resumenes.append(resumen)
                continue
            resumen.cargadas = len(reconciliado.capacidades)
            resumen.por_metodo = reconciliado.por_metodo

        contraste = contrastar(conn, filas_crudas, codigo, periodo, servicio)
        resumen.comparados = contraste.comparados
        resumen.acuerdo = contraste.acuerdo
        resumenes.append(resumen)

    return resumenes
