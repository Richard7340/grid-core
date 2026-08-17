"""Lee las fichas de normativa autonómica y las deja listas para la base.

Las fichas de `config/normativa/` son la fuente de verdad: van en git, se revisan y se
corrigen como código. Cada una es el resultado de haber leído boletines, y guarda tanto lo
que vale como lo que NO vale: una norma derogada o anulada por el Constitucional sigue
circulando por informes, y tenerla marcada evita citarla como derecho vivo.

Aquí no se interpreta nada: se traduce el fichero a los objetos del sistema, y son ellos
los que exigen que todo plazo y todo umbral lleve su norma y su artículo.
"""

import json
from pathlib import Path

from grid_core.tramitacion.clasificacion import Regla
from grid_core.tramitacion.ruta import Entregable, Hito

CARPETA_NORMATIVA = Path(__file__).resolve().parents[3] / "config" / "normativa"


def leer_ficha(ruta: Path) -> dict:
    """Lee una ficha y rellena lo que puede faltar, sin inventar contenido."""
    ficha = json.loads(ruta.read_text(encoding="utf-8"))
    for norma in ficha.get("normas", []):
        norma.setdefault("estado", "vigente")
    for lista in ("hitos", "reglas", "condiciones"):
        ficha.setdefault(lista, [])
    return ficha


def fichas() -> list[dict]:
    return [leer_ficha(ruta) for ruta in sorted(CARPETA_NORMATIVA.glob("*.json"))]


def comunidades_disponibles() -> list[str]:
    return sorted(f["comunidad"] for f in fichas())


def _norma_citada(ficha: dict, clave: str) -> tuple[str, str]:
    """Del alias interno al título real. Guardar el alias dejaría el dato sin citar."""
    for norma in ficha["normas"]:
        if norma["clave"] == clave:
            return norma["titulo"], norma["url"]
    raise KeyError(f"{ficha['comunidad']}: no existe la norma '{clave}'")


def reglas_de_ficha(ficha: dict) -> list[Regla]:
    """Los umbrales que deciden qué régimen le toca a un proyecto."""
    return [
        Regla(
            comunidad=ficha["comunidad"],
            consecuencia=r["consecuencia"],
            norma=_norma_citada(ficha, r["norma"])[0],
            articulo=r["articulo"],
            tecnologia=r.get("tecnologia"),
            potencia_min_mw=r.get("potencia_min_mw"),
            potencia_max_mw=r.get("potencia_max_mw"),
            superficie_min_ha=r.get("superficie_min_ha"),
            superficie_max_ha=r.get("superficie_max_ha"),
        )
        for r in ficha["reglas"]
    ]


def hitos_de_ficha(ficha: dict) -> list[Hito]:
    """Las paradas del procedimiento, con sus entregables."""
    return [
        Hito(
            comunidad=ficha["comunidad"],
            nombre=h["nombre"],
            orden=h["orden"],
            norma=_norma_citada(ficha, h["norma"])[0],
            articulo=h["articulo"],
            plazo_legal_meses=h.get("plazo_legal_meses"),
            silencio=h.get("silencio", ""),
            aplica_a=tuple(h.get("aplica_a", ())),
            dentro_de=h.get("dentro_de"),
            suspende=h.get("suspende"),
            entregables=tuple(
                Entregable(
                    nombre=e["nombre"],
                    descripcion=e["descripcion"],
                    obligatorio=e.get("obligatorio", True),
                    norma=e.get("articulo", ""),
                )
                for e in h.get("entregables", [])
            ),
        )
        for h in ficha["hitos"]
    ]


def todas_las_reglas() -> list[Regla]:
    """Las reglas de todas las comunidades cargadas, para clasificar de una pasada."""
    return [regla for ficha in fichas() for regla in reglas_de_ficha(ficha)]


def todos_los_hitos() -> list[Hito]:
    return [hito for ficha in fichas() for hito in hitos_de_ficha(ficha)]
