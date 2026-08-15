"""Ingesta de una fuente: descubre lo publicado, descarga y carga lo que falte."""

from grid_core.ingesta.descarga import CABECERAS_NAVEGADOR, DescargaFallida, descargar
from grid_core.ingesta.descubrimiento import enlaces_de_capacidad
from grid_core.ingesta.fuentes import FUENTES, Fuente
from grid_core.ingesta.motor import ResumenIngesta, ingerir_fichero

PAGINA_DE_SERVICIO = {"gen": "pagina_generacion", "dem": "pagina_demanda"}


def cabeceras_de(fuente: Fuente) -> dict[str, str] | None:
    """Las de navegador solo para quien las exige; con el resto nos identificamos."""
    return CABECERAS_NAVEGADOR if fuente.exige_navegador else None


def periodos_publicados(fuente: Fuente, servicio: str) -> dict[str, str]:
    """Lee la página de la distribuidora y devuelve {periodo: url}."""
    pagina = getattr(fuente, PAGINA_DE_SERVICIO[servicio])
    html = descargar(pagina, cabeceras=cabeceras_de(fuente)).decode("utf-8", errors="replace")
    return enlaces_de_capacidad(html, fuente.base)


def ingerir_fuente(conn, codigo: str, periodo: str | None = None) -> list[ResumenIngesta]:
    """Ingiere un periodo concreto, o el más reciente publicado si no se indica ninguno."""
    fuente = FUENTES[codigo]
    resumenes = []

    for servicio in PAGINA_DE_SERVICIO:
        try:
            enlaces = periodos_publicados(fuente, servicio)
        except DescargaFallida as error:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=periodo or "?", servicio=servicio,
                    estado="fuente_no_disponible", incidencias=[str(error)],
                )
            )
            continue

        if not enlaces:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=periodo or "?", servicio=servicio,
                    estado="sin_enlaces",
                    incidencias=["La página no publicó ningún enlace reconocible"],
                )
            )
            continue

        objetivo = periodo or max(enlaces)
        if objetivo not in enlaces:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=objetivo, servicio=servicio,
                    estado="periodo_no_publicado",
                    incidencias=[f"Disponibles: {', '.join(sorted(enlaces))}"],
                )
            )
            continue

        url = enlaces[objetivo]
        try:
            contenido = descargar(url, cabeceras=cabeceras_de(fuente))
        except DescargaFallida as error:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=objetivo, servicio=servicio,
                    estado="descarga_fallida", incidencias=[str(error)],
                )
            )
            continue

        resumenes.append(
            ingerir_fichero(
                conn, fuente=fuente, contenido=contenido,
                nombre_fichero=url.rsplit("/", 1)[-1], periodo=objetivo, servicio=servicio,
            )
        )

    return resumenes


def periodos_pendientes(
    conn, codigo: str, publicados: dict[str, str], servicio: str
) -> list[str]:
    """Los periodos que la fuente publica y todavía no se han cargado PARA ESE SERVICIO.

    'ya_cargado' cuenta como cargado: el dato está en la base aunque lo trajera el
    master. Sin esto se volvería a pedir el mismo fichero a la web cada mes para
    descubrir otra vez que ya lo teníamos.
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT periodo FROM red.carga "
            "WHERE fuente = %s AND servicio = %s AND estado IN ('ok', 'ya_cargado')",
            (codigo, servicio),
        )
        ya_cargados = {fila[0] for fila in cur.fetchall()}

    return sorted(p for p in publicados if p not in ya_cargados)


def recuperar_historico(conn, codigo: str, rehacer: bool = False) -> list[ResumenIngesta]:
    """Carga de una vez todos los periodos que la fuente aún tiene publicados."""
    fuente = FUENTES[codigo]
    resumenes = []

    for servicio in PAGINA_DE_SERVICIO:
        try:
            enlaces = periodos_publicados(fuente, servicio)
        except DescargaFallida as error:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo="?", servicio=servicio,
                    estado="fuente_no_disponible", incidencias=[str(error)],
                )
            )
            continue

        pendientes = (
            sorted(enlaces) if rehacer
            else periodos_pendientes(conn, codigo, enlaces, servicio)
        )
        for periodo in pendientes:
            try:
                contenido = descargar(enlaces[periodo], cabeceras=cabeceras_de(fuente))
            except DescargaFallida as error:
                resumenes.append(
                    ResumenIngesta(
                        fuente=codigo, periodo=periodo, servicio=servicio,
                        estado="descarga_fallida", incidencias=[str(error)],
                    )
                )
                continue

            resumenes.append(
                ingerir_fichero(
                    conn, fuente=fuente, contenido=contenido,
                    nombre_fichero=enlaces[periodo].rsplit("/", 1)[-1],
                    periodo=periodo, servicio=servicio, rehacer=rehacer,
                )
            )

    return resumenes
