"""Qué pasa cuando el promotor NO consigue acuerdo con el propietario del suelo.

Hay un hecho que gobierna todo este módulo y que conviene decir antes que nada: **un
almacenamiento electroquímico stand-alone no puede expropiar**. No tiene declaración de
utilidad pública. Y no es un descuido del legislador: la tuvo veintinueve días, del 25 de
junio al 23 de julio de 2025, porque se la dio un decreto-ley dictado tras el apagón de
abril; el Congreso derogó ese decreto y la perdió con él. Cuando el Gobierno volvió al
asunto en marzo de 2026, reintrodujo la utilidad pública solo para el bombeo hidráulico.

Para un modelo financiero eso cambia la naturaleza del suelo. En una fotovoltaica el suelo
es una variable que se negocia con una palanca detrás. En un BESS greenfield es una
condición previa: si el propietario dice que no, el proyecto se mueve o muere. Es una razón
jurídica añadida a la brecha de rentabilidad que ya teníamos medida entre el greenfield y
la hibridación.

Lo segundo que conviene saber es que, desde marzo de 2026, la expropiación dejó de ser la
primera carta para ser la última: hay que acreditar acuerdos sobre el 50% de la superficie
ANTES de pedir la utilidad pública. Y la única vía para superar ese umbral depende de una
figura, la «instalación energética estratégica», que no está definida en la ley y no tiene
procedimiento publicado. Quien se queda en el 45% hoy no tiene puerta.
"""

import json
from dataclasses import dataclass
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[3] / "config" / "expropiacion.json"


@dataclass
class Facultad:
    """Si esta tecnología puede expropiar, y por qué. `puede=None` es una laguna real."""

    tecnologia: str
    puede: bool | None
    norma: str
    articulo: str
    nota: str


def _catalogo() -> dict:
    return json.loads(FICHERO.read_text(encoding="utf-8"))


def puede_expropiar(tecnologia: str) -> Facultad:
    """¿Tiene esta tecnología declaración de utilidad pública?

    Devuelve `puede=None` cuando la ley no lo resuelve, en vez de elegir una respuesta.
    Un híbrido de baterías con generación es exactamente ese caso: Cataluña lo nombra,
    el Estado no.
    """
    for q in _catalogo()["quien_puede_expropiar"]:
        if q["tecnologia"] == tecnologia:
            return Facultad(
                tecnologia=q["tecnologia"],
                puede=q["puede"],
                norma=q["norma"],
                articulo=q["articulo"],
                nota=q["nota"] or "",
            )
    raise KeyError(f"tecnología desconocida en el régimen de expropiación: '{tecnologia}'")


def umbral_de_acuerdo(tecnologia: str, comunidad: str | None = None) -> dict:
    """Qué porcentaje de superficie hay que tener acordado antes de pedir la expropiación.

    El umbral autonómico manda sobre el estatal cuando existe: Cataluña pide el 85% y
    Castilla y León mide además fincas, no solo superficie. Esas reglas son anteriores a
    la estatal y siguen vivas: se acumulan, no se sustituyen.
    """
    catalogo = _catalogo()
    candidatos = [
        u for u in catalogo["umbrales_de_acuerdo_previo"]
        if tecnologia in u["tecnologias"]
    ]

    # El umbral de la comunidad manda cuando existe; si no, se cae al estatal.
    propio = next((u for u in candidatos if u["comunidad"] == comunidad), None)
    estatal = next((u for u in candidatos if u["comunidad"] is None), None)
    elegido = propio if (comunidad and propio) else estatal

    if elegido is None:
        raise KeyError(f"sin umbral definido para '{tecnologia}'")

    estrategica = catalogo["instalacion_estrategica"]
    return {
        **elegido,
        "si_no_se_alcanza": (
            "Solo se puede superar acreditando 12 meses sin acuerdo Y la declaración de "
            "«instalación energética estratégica», que no está definida en la ley y no "
            "tiene procedimiento reglado publicado: en la práctica, quien se queda por "
            "debajo no tiene puerta. " + estrategica["problema"]
        ),
    }


def que_no_se_puede_expropiar() -> list:
    return _catalogo()["que_no_se_puede_expropiar"]


def franja_de_restriccion() -> dict:
    """Lo que la servidumbre prohíbe aunque no compre el suelo."""
    return _catalogo()["franja_de_restriccion"]


def valoracion() -> dict:
    """Cómo se calcula el justiprecio, y qué de eso NO está verificado."""
    return _catalogo()["valoracion"]


def plazos() -> list:
    return _catalogo()["plazos"]


def plazo_de(hito: str) -> dict:
    for p in plazos():
        if p["hito"] == hito:
            return {**p, "nota": p.get("nota", "")}
    raise KeyError(f"hito desconocido: '{hito}'")


def asimetria() -> dict:
    """La ocupación es rápida y el pago lentísimo: hay que provisionarlo como pasivo."""
    return _catalogo()["asimetria_clave"]
