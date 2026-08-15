"""Qué capa hay que consultar para un tema en un sitio, y de dónde sale.

Ninguna comunidad publica todo, y los huecos no se reparten igual: siete no tienen capa
propia de inundabilidad y remiten al SNCZI del ministerio, y en Canarias las vías
pecuarias son competencia de los cabildos, no de la comunidad. Sin cadena de respaldo,
esas zonas saldrían limpias por no tener fuente, que es la mentira más cara que puede
contar una prefactibilidad.

El orden es autonómica → nacional → sin fuente. La autonómica manda porque es la que
maneja la administración que autoriza el proyecto; la nacional cubre el hueco; y cuando
no hay ninguna se dice, para que el informe pueda escribir "sin fuente pública
consultable" en lugar de "sin afección".
"""

from dataclasses import dataclass

from grid_core.capas.catalogo import Entrada


@dataclass
class Consulta:
    """La capa concreta que responde a un tema en un ámbito, o la ausencia de fuente."""

    tema: str
    ambito: str
    origen: str = "sin_fuente"  # autonomico | nacional | sin_fuente
    servicio: str | None = None
    url: str | None = None
    protocolo: str | None = None
    capa: str | None = None
    titulo: str | None = None

    @property
    def hay_fuente(self) -> bool:
        return self.servicio is not None


def _buscar(catalogo: list[Entrada], tema: str, ambito: str):
    """La primera capa viva de ese ámbito que responda al tema."""
    for entrada in catalogo:
        if entrada.estado != "vivo" or entrada.ambito != ambito:
            continue
        for capa in entrada.capas:
            if tema in capa.get("temas", ()):
                return entrada, capa
    return None


def resolver(catalogo: list[Entrada], tema: str, ambito: str) -> Consulta:
    """Dónde preguntar por un tema en un ámbito, cayendo a la fuente nacional si hace falta."""
    for origen, donde in (("autonomico", ambito), ("nacional", "nacional")):
        encontrado = _buscar(catalogo, tema, donde)
        if encontrado:
            entrada, capa = encontrado
            return Consulta(
                tema=tema, ambito=ambito, origen=origen, servicio=entrada.id,
                url=entrada.url, protocolo=entrada.protocolo,
                capa=capa["nombre"], titulo=capa["titulo"],
            )

    return Consulta(tema=tema, ambito=ambito)


def cuadro(
    catalogo: list[Entrada], temas: list[str], ambitos: list[str]
) -> dict[str, dict[str, Consulta]]:
    """El mapa completo de qué está cubierto y por quién, para verlo de un vistazo."""
    return {
        tema: {ambito: resolver(catalogo, tema, ambito) for ambito in ambitos}
        for tema in temas
    }


def huecos(
    catalogo: list[Entrada], temas: list[str], ambitos: list[str]
) -> list[tuple[str, str]]:
    """(tema, ámbito) de lo que nadie publica y por tanto no se puede comprobar.

    Se pregunta al catálogo en vez de anotarse en un documento, porque un documento
    envejece en silencio y esto no: en cuanto una administración publique la capa que
    falta, deja de aparecer aquí sola.
    """
    return sorted(
        (tema, ambito)
        for tema in temas
        for ambito in ambitos
        if not resolver(catalogo, tema, ambito).hay_fuente
    )
