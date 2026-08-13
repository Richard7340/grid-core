"""Ingesta de una fuente: descubre lo publicado, descarga y carga lo que falte."""

from grid_core.ingesta.descarga import DescargaFallida, descargar
from grid_core.ingesta.descubrimiento import enlaces_de_capacidad
from grid_core.ingesta.fuentes import FUENTES, Fuente
from grid_core.ingesta.motor import ResumenIngesta, ingerir_fichero

PAGINA_DE_SERVICIO = {"gen": "pagina_generacion", "dem": "pagina_demanda"}


def periodos_publicados(fuente: Fuente, servicio: str) -> dict[str, str]:
    """Lee la página de la distribuidora y devuelve {periodo: url}."""
    pagina = getattr(fuente, PAGINA_DE_SERVICIO[servicio])
    html = descargar(pagina).decode("utf-8", errors="replace")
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
            contenido = descargar(url)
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
