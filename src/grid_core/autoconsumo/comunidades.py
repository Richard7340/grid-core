"""Qué figura sirve para montar una comunidad energética, y dónde tiene sentido.

La conclusión más útil de todo este bloque es incómoda: **la figura que más se anuncia es
la que peor está regulada**. La comunidad ciudadana de energía existe en la ley española
desde 2023, pero el artículo que la regula empieza literalmente con «En los términos en los
que reglamentariamente se establezca» y termina remitiendo a un reglamento «que permita el
acceso a la actividad». Ese reglamento no existe. El Gobierno se dio tres meses para
aprobarlo en marzo de 2026; el plazo venció en junio y a agosto no se ha publicado, cosa
que se verificó recorriendo los sumarios del BOE día a día.

De ahí sale el consejo operativo que da este módulo: **hoy se monta una comunidad de
energías renovables, no una comunidad ciudadana de energía**. La primera tiene régimen
legal completo y no depende de nada pendiente.

Y de ahí sale también el nudo del caso más interesante para el negocio. En un polígono con
grandes industrias la comunidad de renovables está VEDADA, porque exige que los socios sean
personas físicas, PYMES o entidades locales. La figura que tocaría usar es justo la que no
tiene reglamento. Este módulo lo dice en vez de callarlo: si solo listara figuras y ayudas
sería un folleto.
"""

import json
from dataclasses import dataclass
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[3] / "config" / "comunidades_energeticas.json"


@dataclass
class Figura:
    clave: str
    nombre: str
    operativa: bool
    exige_proximidad: bool
    proximidad_km: int | None
    proximidad_norma: str | None
    proximidad_nota: str
    solo_renovables: bool
    quien_puede_ser_socio: str
    limite_empresas: str
    actividades: list
    norma: str
    nota: str


def _catalogo() -> dict:
    return json.loads(FICHERO.read_text(encoding="utf-8"))


def figuras() -> list:
    return [Figura(**f) for f in _catalogo()["figuras"]]


def figura(clave: str) -> Figura:
    for f in figuras():
        if f.clave == clave:
            return f
    raise KeyError(f"figura desconocida: '{clave}'. Las dos que existen son CER y CCE.")


def figura_recomendada(contexto: str, hay_grandes_empresas: bool = False) -> dict:
    """Qué figura usar aquí, y por qué. Incluye el aviso cuando la respuesta es mala.

    El caso que importa es el polígono con grandes industrias: la comunidad de renovables
    no las admite como socias, así que tocaría la ciudadana, que es la que no tiene
    reglamento. Devolver solo el nombre de la figura ocultaría justo eso.
    """
    cer, cce = figura("CER"), figura("CCE")

    if hay_grandes_empresas:
        return {
            "figura": cce.clave,
            "operativa": cce.operativa,
            "motivo": (
                "La comunidad de energías renovables está VEDADA aquí: exige que los "
                "socios sean personas físicas, PYMES o autoridades locales, y que la "
                "participación de empresas privadas no sea su actividad principal. Una "
                "gran industria no cabe."
            ),
            "aviso": (
                "Pero la comunidad ciudadana de energía, que sería la figura correcta, no "
                "tiene reglamento de acceso a la actividad. Mientras no se publique, la "
                "alternativa practicable es un autoconsumo colectivo sin figura "
                "comunitaria."
            ),
            "norma": cce.norma,
        }

    return {
        "figura": cer.clave,
        "operativa": cer.operativa,
        "motivo": (
            "La comunidad de energías renovables tiene régimen legal completo y no depende "
            "de ningún reglamento pendiente."
        ),
        "aviso": (
            f"Recuerda el requisito de proximidad: la única cifra publicada son "
            f"{cer.proximidad_km} km, y solo a efectos de la orden de ayudas."
        ),
        "norma": cer.norma,
    }


def es_municipio_de_reto_demografico(
    habitantes: int,
    es_urbano: bool = False,
    habitantes_mayor_entidad: int | None = None,
) -> bool:
    """¿Entra el municipio en la definición que da acceso preferente a los fondos?

    La definición tiene DOS ramas y la segunda se olvida siempre: además de los municipios
    de hasta 5.000 habitantes, entran los NO urbanos de hasta 20.000 en los que todas sus
    entidades singulares de población sean de hasta 5.000. Un municipio disperso de 15.000
    habitantes puede entrar; uno urbano del mismo tamaño, no.
    """
    r = _catalogo()["reto_demografico"]

    if habitantes <= r["habitantes_max"]:
        return True
    if es_urbano or habitantes > r["habitantes_max_no_urbano"]:
        return False
    if habitantes_mayor_entidad is None:
        return False
    return habitantes_mayor_entidad <= r["habitantes_max_entidad_singular"]


def competencia_municipal() -> dict:
    """Desde marzo de 2026 es competencia PROPIA, y eso quitó un freno real."""
    return _catalogo()["competencia_municipal"]


def normativa_de(comunidad: str) -> dict | None:
    """Qué aporta esa comunidad autónoma, o None si no tiene norma propia localizada.

    Devolver None en vez de reventar porque no tener norma propia no es un error: es
    información. Y porque solo se verificaron cuatro comunidades, así que la ausencia
    aquí no prueba que no exista.
    """
    for n in _catalogo()["normativa_autonomica"]:
        if n["comunidad"] == comunidad:
            return n
    return None


def formas_juridicas() -> list:
    return _catalogo()["formas_juridicas"]


def ayudas() -> list:
    return _catalogo()["ayudas"]


def pendiente_de_publicar() -> list:
    """Lo que la ley ordenó y no ha salido. Saberlo vale más que un folleto de ayudas."""
    return _catalogo()["pendiente_de_publicar"]


def lo_que_se_confunde() -> list:
    """Las confusiones frecuentes, con la norma que las desmiente."""
    return _catalogo()["lo_que_se_confunde"]
