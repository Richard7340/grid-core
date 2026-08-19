"""Ingesta de la capacidad de la red de transporte de REE.

Es distinta de la de las distribuidoras en tres cosas:

1. El fichero es un Excel con cabecera de tres niveles, no un CSV plano.
2. Solo el mes en curso aparece enlazado en la web. Los meses anteriores siguen en el
   servidor pero hay que construir su URL, y el día de publicación varía entre el 1 y
   el 5 según el mes.
3. El nombre del fichero cambió en marzo de 2026: antes era
   `Capacidad_de_acceso_a_RdT_ED_DDMmmAA.xlsx` y ahora `YYYY_MM_DD_GRT_generacion.xlsx`.

Se prefiere siempre el XLSX sobre el CSV porque solo el Excel trae las hojas de Leyenda
y de Zonas, y las zonas dicen qué nudos comparten capacidad.
"""

from dataclasses import dataclass

from grid_core.ingesta.descarga import DescargaFallida, descargar
from grid_core.ingesta.descubrimiento import enlaces_de_capacidad
from grid_core.ingesta.registro import anotar_carga, ultima_carga
from grid_core.ingesta.ree import leer_transporte, leer_zonas
from grid_core.repositorio import (
    PeriodoYaCargado,
    guardar_capacidad_rdt,
    guardar_nudos,
    guardar_zonas,
)

PAGINA_REE = (
    "https://www.ree.es/es/clientes/generador/acceso-conexion/conoce-la-capacidad-de-acceso"
)
BASE_REE = "https://www.ree.es"
CARPETA = "https://www.ree.es/sites/default/files/12_CLIENTES/Documentos/"
FUENTE = "REE"

# Días en los que REE ha publicado a lo largo de 2026. No es fijo.
DIAS_HABITUALES = ("01", "02", "03", "04", "05")

MESES_CORTOS = {
    "01": "Ene", "02": "Feb", "03": "Mar", "04": "Abr", "05": "May", "06": "Jun",
    "07": "Jul", "08": "Ago", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dic",
}

# Desde marzo de 2026 el nombre del fichero cambió.
PRIMER_PERIODO_FORMATO_NUEVO = "2026-03"


@dataclass
class ResumenTransporte:
    periodo: str
    nudos: int = 0
    capacidades: int = 0
    zonas: int = 0
    estado: str = "ok"
    detalle: str = ""


def urls_candidatas(periodo: str) -> list[str]:
    """URLs posibles del fichero de un periodo, de la más probable a la menos.

    Se prueban varios días porque REE publica entre el 1 y el 5 sin regla fija, y para
    los meses anteriores a marzo de 2026 también el nombre antiguo.
    """
    anio, mes = periodo.split("-")
    urls = [f"{CARPETA}{anio}_{mes}_{dia}_GRT_generacion.xlsx" for dia in DIAS_HABITUALES]

    if periodo < PRIMER_PERIODO_FORMATO_NUEVO:
        corto = MESES_CORTOS[mes]
        breve = anio[2:]
        urls += [
            f"{CARPETA}Capacidad_de_acceso_a_RdT_ED_{dia}{corto}{breve}.xlsx"
            for dia in DIAS_HABITUALES
        ]

    return urls


def periodos_publicados() -> dict[str, str]:
    """Lo que REE tiene enlazado hoy en su página (normalmente solo el mes en curso)."""
    html = descargar(PAGINA_REE).decode("utf-8", errors="replace")
    return enlaces_de_capacidad(html, BASE_REE, preferir="xlsx")


def _descargar_periodo(periodo: str, enlazados: dict[str, str]) -> tuple[bytes, str] | None:
    """Baja el fichero de un periodo, del enlace de la página o probando URLs."""
    if periodo in enlazados and enlazados[periodo].lower().endswith(".xlsx"):
        return descargar(enlazados[periodo]), enlazados[periodo]

    for url in urls_candidatas(periodo):
        try:
            return descargar(url), url
        except DescargaFallida:
            continue
    return None


def ingerir_transporte(conn, periodo: str, rehacer: bool = False) -> ResumenTransporte:
    """Carga la capacidad de transporte de un periodo."""
    resumen = ResumenTransporte(periodo=periodo)

    if not rehacer and ultima_carga(conn, FUENTE, "rdt"):
        cargados = {
            fila[0]
            for fila in _periodos_cargados(conn)
        }
        if periodo in cargados:
            resumen.estado = "ya_cargado"
            return resumen

    try:
        enlazados = periodos_publicados()
    except DescargaFallida as error:
        resumen.estado = "fuente_no_disponible"
        resumen.detalle = str(error)
        return resumen

    descarga = _descargar_periodo(periodo, enlazados)
    if descarga is None:
        resumen.estado = "no_publicado"
        resumen.detalle = "ninguna de las URLs candidatas respondió"
        return resumen

    contenido, url = descarga
    return guardar_periodo_de_transporte(
        conn, contenido=contenido, url=url, periodo=periodo, rehacer=rehacer
    )


def guardar_periodo_de_transporte(
    conn, contenido: bytes, url: str, periodo: str, rehacer: bool = False
) -> ResumenTransporte:
    """Interpreta el fichero de REE y lo mete en la base, dejando cada fila trazada.

    Separado de la descarga porque son dos cosas distintas: bajar el fichero depende de
    la red y de que REE lo tenga publicado; interpretarlo y guardarlo, no.
    """
    from grid_core.ingesta.descarga import huella

    resumen = ResumenTransporte(periodo=periodo)
    lote = leer_transporte(contenido, periodo=periodo)

    if not lote.nudos:
        resumen.estado = "sin_datos"
        resumen.detalle = "el fichero se descargó pero no se pudo interpretar"
        return resumen

    # La carga se abre ANTES de guardar, para que cada fila pueda apuntar a ella y se
    # pueda volver al fichero original a comparar. Nace en `en_curso` y solo pasa a `ok`
    # cuando el dato ya entró: un guardado a medias no cuenta como periodo cargado, que
    # era la razón por la que antes se anotaba al final.
    carga_id = anotar_carga(
        conn, fuente=FUENTE, periodo=periodo, servicio="rdt",
        fichero=url.rsplit("/", 1)[-1], sha256=huella(contenido),
        filas=len(lote.nudos), estado="en_curso",
        incidencias=sorted(set(lote.columnas_no_encontradas)),
    )

    guardar_nudos(conn, lote.nudos, carga_id=carga_id)
    try:
        guardar_capacidad_rdt(conn, lote.capacidades, carga_id=carga_id, rehacer=rehacer)
    except PeriodoYaCargado:
        resumen.estado = "ya_cargado"
        resumen.nudos = len(lote.nudos)
        return resumen

    # Las zonas de capacidad compartida vienen del mismo Excel (solo si es el XLSX: el
    # CSV no trae la hoja de Zonas). Sin ellas la capacidad EFECTIVA no se puede calcular,
    # pero su ausencia no debe tumbar una ingesta que sí trajo nudos y capacidad.
    zonas = leer_zonas(contenido, periodo=periodo)
    resumen.zonas = guardar_zonas(conn, zonas, carga_id=carga_id)

    anotar_carga(
        conn, fuente=FUENTE, periodo=periodo, servicio="rdt",
        fichero=url.rsplit("/", 1)[-1], sha256=huella(contenido),
        filas=len(lote.nudos), estado="ok",
        incidencias=sorted(set(lote.columnas_no_encontradas)),
    )

    resumen.nudos = len(lote.nudos)
    resumen.capacidades = len(lote.capacidades)
    return resumen


def _periodos_cargados(conn) -> list[tuple[str]]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT periodo FROM red.carga WHERE fuente = %s AND estado = 'ok'",
            (FUENTE,),
        )
        return cur.fetchall()


def recuperar_historico_transporte(
    conn, desde: str = "2026-02", hasta: str | None = None, rehacer: bool = False
) -> list[ResumenTransporte]:
    """Intenta cargar todos los periodos entre dos fechas.

    REE deja los ficheros viejos accesibles aunque los quite de la página, así que se
    puede reconstruir el histórico. Los que no respondan se marcan y no cortan el resto.
    """
    from datetime import date

    anio, mes = (int(x) for x in desde.split("-"))
    if hasta is None:
        hoy = date.today()
        hasta = f"{hoy.year:04d}-{hoy.month:02d}"

    resumenes = []
    periodo = f"{anio:04d}-{mes:02d}"
    while periodo <= hasta:
        resumenes.append(ingerir_transporte(conn, periodo, rehacer=rehacer))
        mes += 1
        if mes > 12:
            mes, anio = 1, anio + 1
        periodo = f"{anio:04d}-{mes:02d}"

    return resumenes
