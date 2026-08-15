"""El catálogo de servicios de capas: qué hay, dónde, y qué respondió la última vez.

Un catálogo de URLs escritas a mano envejece mal y no avisa. El de la torre apuntaba a un
servidor del ministerio que llevaba meses devolviendo errores, y nadie se enteró porque
seguía contestando 200. Aquí cada entrada guarda lo que el servidor dijo de sí mismo y
cuándo se le preguntó, de modo que un servicio muerto se ve de un vistazo.

Añadir una capa es añadir una entrada; el motor no se toca.
"""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from grid_core.capas.sonda import sondear as sondear_por_defecto
from grid_core.capas.temas import clasificar

SEVERIDADES = ("bloqueante", "condicionante_alto", "condicionante_medio", "informativo")


@dataclass
class Entrada:
    """Un servicio de capas, con lo declarado y lo comprobado."""

    id: str
    organismo: str
    ambito: str  # "nacional" o el nombre de la comunidad autónoma
    tema: str
    severidad: str
    url: str
    protocolo: str  # WMS | WFS
    # De dónde salió la URL. Sin esto no se puede volver a comprobar el origen.
    fuente_documental: str = ""

    # Lo que respondió el servidor. Se rellena al verificar, no se escribe a mano.
    estado: str = "sin_sondear"
    version: str = ""
    titulo: str = ""
    capas: list[dict] = field(default_factory=list)
    detalle: str = ""
    verificado_en: str | None = None


def verificar(catalogo: list[Entrada], sondear=sondear_por_defecto, ahora: str | None = None) -> None:
    """Pregunta a cada servicio y anota lo que conteste. Modifica el catálogo en sitio.

    Los servicios caídos no se borran: se quedan con su motivo y su fecha. Saber que una
    fuente se intentó y falló vale tanto como saber que funciona, porque es lo que
    permite decir en un informe "sin afección conocida" en vez de "sin afección".
    """
    momento = ahora or datetime.now(timezone.utc).isoformat(timespec="seconds")

    for entrada in catalogo:
        # Una capa declarada sin URL es una ausencia conocida (gasoductos, servidumbres
        # aeronáuticas): no hay servicio público que consultar. Se le pone fecha para
        # dejar constancia de que se revisó, pero no se sondea ni se pisa su estado.
        if not entrada.url:
            entrada.verificado_en = momento
            continue

        servicio = sondear(entrada.url, entrada.protocolo)
        entrada.estado = servicio.estado
        entrada.detalle = servicio.detalle
        entrada.verificado_en = momento
        if servicio.estado == "vivo":
            entrada.version = servicio.version
            entrada.titulo = servicio.titulo
            entrada.capas = [
                {"nombre": n, "titulo": t, "temas": sorted(clasificar(n, t))}
                for n, t in servicio.capas
            ]


def capas_de_tema(
    catalogo: list[Entrada], tema: str, ambito: str | None = None
) -> list[tuple[str, str, str]]:
    """(servicio, capa, título) de las capas que responden a un tema.

    Solo de servicios vivos: una capa catalogada en un servidor que no contesta no
    sirve para nada, y ofrecerla llevaría a dar por consultado lo que no se consultó.
    """
    return [
        (entrada.id, capa["nombre"], capa["titulo"])
        for entrada in catalogo
        if entrada.estado == "vivo" and (ambito is None or entrada.ambito == ambito)
        for capa in entrada.capas
        if tema in capa.get("temas", ())
    ]


def vivos(catalogo: list[Entrada]) -> list[Entrada]:
    return [e for e in catalogo if e.estado == "vivo"]


def por_severidad(catalogo: list[Entrada], severidad: str) -> list[Entrada]:
    return [e for e in catalogo if e.severidad == severidad]


NOTA = (
    "Catálogo de servicios oficiales de capas. Cada entrada guarda lo que el servidor "
    "respondió y cuándo: 'estado' y 'capas' NO se escriben a mano, los rellena "
    "grid_core.capas.catalogo.verificar()."
)


def guardar(catalogo: list[Entrada], ruta: Path | str) -> None:
    """Escribe el catálogo en JSON legible: se versiona en git y se lee a mano."""
    documento = {
        "_nota": NOTA,
        "_generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "servicios": [asdict(e) for e in catalogo],
    }
    Path(ruta).write_text(
        json.dumps(documento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def cargar(ruta: Path | str) -> list[Entrada]:
    documento = json.loads(Path(ruta).read_text(encoding="utf-8"))
    return [Entrada(**servicio) for servicio in documento["servicios"]]
