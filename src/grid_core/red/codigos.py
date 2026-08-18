"""Qué le exige la red a un proyecto por el hecho de ser del tamaño que es.

Los códigos de red son los costes que aparecen tarde. Un promotor cierra el presupuesto de
EPC y después descubre que su categoría le obliga a soportar huecos de tensión, a compensar
reactiva en el punto de conexión o a estar adscrito a un centro de control. Nada de eso está
en el precio del módulo ni en el del aerogenerador.

Tres cosas conviene tener claras antes de leer el código:

- **La categoría la decide España, no Europa.** El Reglamento fija un TECHO para el umbral
  y deja que cada Estado lo baje. España lo bajó mucho: tipo B desde 100 kW y tipo C desde
  5 MW, cuando el techo de la zona síncrona continental permite 1 MW y 50 MW. Un parque de
  6 MW es aquí tipo C, con regulación potencia-frecuencia y modelos de simulación; con el
  umbral máximo europeo sería tipo B y no arrastraría ninguna de las dos cosas.

- **Los escalones de coste no coinciden con las fronteras de categoría.** El de la reactiva
  está en 15 MW y el del centro de control en 5 MW. Ninguno cambia la letra, pero los dos
  cambian el presupuesto. Son los sitios donde un proyecto se encarece sin que nada en su
  clasificación lo anuncie.

- **Aquí no hay ni un euro.** Se buscó y no existe ninguna cifra publicada con respaldo de
  lo que cuesta cumplir estos requisitos: ni €/MW de compensación de reactiva, ni coste de
  certificación, ni de centro de control. Inventarla sería peor que no darla. Lo único
  oficial que hay es de signo contrario y muy relevante para el negocio: el operador del
  sistema estima que cada MW SIN capacidad de soportar huecos de tensión resta varias
  decenas de MW de capacidad de acceso en el nudo. Cumplir no solo cuesta: libera red.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[3] / "config" / "codigos_red.json"

# Por debajo de esto no hay módulo significativo: el código de red no le aplica.
POTENCIA_MINIMA_MW = 0.0008


@dataclass
class Exigencias:
    """Lo que la red le pide a un proyecto concreto, con la norma de cada cosa."""

    categoria: str | None
    potencia_mw: float
    tension_kv: float
    tecnologia: str
    requisitos: list = field(default_factory=list)
    con_capex: list = field(default_factory=list)
    escalones: list = field(default_factory=list)
    norma_de: dict = field(default_factory=dict)
    cumple_rfg: bool = True
    cumple_dcc: bool = False
    exento_de_certificaciones: bool = False
    nota_almacenamiento: str = ""
    # No hay cifra publicada con respaldo. Se deja explícito para que nadie lo confunda
    # con un cero.
    coste_estimado_eur: float | None = None


@dataclass
class ExigenciasDeDemanda:
    """La demanda va por otro código y no se clasifica por letras."""

    potencia_mw: float
    categoria: None = None
    afeccion_significativa: bool = False
    factor_de_potencia: str = ""
    norma: str = ""
    articulo: str = ""


def _catalogo() -> dict:
    return json.loads(FICHERO.read_text(encoding="utf-8"))


def techo_europeo() -> dict:
    """El máximo que el Reglamento permite fijar a un Estado miembro."""
    return _catalogo()["techo_europeo"]


def efecto_en_capacidad_de_acceso() -> dict:
    """La única magnitud oficial publicada, y va en sentido contrario al coste."""
    return _catalogo()["capacidad_de_acceso"]


def en_tramitacion() -> list:
    """Lo que viene pero todavía no es derecho. No sirve para comprometer un presupuesto."""
    return _catalogo()["en_tramitacion"]


def categoria_de(
    potencia_mw: float, tension_kv: float, peninsular: bool = True
) -> str | None:
    """La letra que le toca: A, B, C o D. None si no llega a módulo significativo.

    La tensión manda sobre la potencia: a partir de la frontera (110 kV en península,
    66 kV fuera) es tipo D aunque el proyecto sea pequeño.
    """
    if potencia_mw <= 0:
        raise ValueError(
            f"potencia imposible: {potencia_mw} MW. Devolver una categoría ante un dato "
            f"roto sería peor que fallar aquí."
        )
    if potencia_mw < POTENCIA_MINIMA_MW:
        return None

    tabla = _catalogo()["umbrales"]["peninsular" if peninsular else "no_peninsular"]
    if tension_kv >= tabla["tension_d_kv"]:
        return "D"

    for franja in tabla["categorias"]:
        techo = franja["pmax_max_mw"]
        if techo is None or potencia_mw <= techo:
            return franja["categoria"]
    return "D"


def potencia_agregada(
    potencias_mw: list, comparten_punto_de_conexion: bool, tension_kv: float = 20.0
) -> float:
    """La potencia que de verdad cuenta para clasificar.

    Partir un proyecto en dos no baja la categoría: si los módulos forman una misma unidad
    económica y comparten punto de conexión, se evalúan por su capacidad agregada. La
    excepción es la baja tensión, que queda fuera de la regla.
    """
    if not potencias_mw:
        return 0.0
    if tension_kv <= _catalogo()["agregacion"]["tension_excluida_kv"]:
        return max(potencias_mw)
    if not comparten_punto_de_conexion:
        return max(potencias_mw)
    return sum(potencias_mw)


def escalones_que_cruza(potencia_mw: float, peninsular: bool = True) -> list:
    """Los saltos de coste que no cambian la letra pero sí el presupuesto."""
    cruzados = []
    for escalon in _catalogo()["escalones_de_coste"]:
        umbral = escalon["umbral_mw"]
        if not peninsular and "umbral_mw_no_peninsular" in escalon:
            umbral = escalon["umbral_mw_no_peninsular"]
        if potencia_mw > umbral:
            cruzados.append(escalon["nombre"])
    return cruzados


def detalle_de_escalon(nombre: str) -> dict:
    for escalon in _catalogo()["escalones_de_coste"]:
        if escalon["nombre"] == nombre:
            return escalon
    raise KeyError(f"escalón desconocido: '{nombre}'")


def exigencias_de(
    potencia_mw: float,
    tension_kv: float,
    tecnologia: str = "FV",
    peninsular: bool = True,
) -> Exigencias:
    """Todo lo que la red le exige a este proyecto, con la norma de cada requisito.

    Se separa lo que implica CAPEX de lo que es solo ajuste o firmware, porque no cuesta
    lo mismo reajustar una protección que compensar reactiva en el punto de conexión.
    """
    catalogo = _catalogo()
    categoria = categoria_de(potencia_mw, tension_kv, peninsular)

    requisitos, con_capex, norma_de = [], [], {}
    for r in catalogo["requisitos"]:
        if categoria not in r["categorias"]:
            continue
        requisitos.append(r["nombre"])
        norma_de[r["nombre"]] = {
            "norma": r["norma"],
            "articulo": r["articulo"],
            "que_exige": r["que_exige"],
        }
        if r.get("capex"):
            con_capex.append(r["nombre"])

    alm = catalogo["almacenamiento"]
    es_almacenamiento = tecnologia.upper().startswith("BESS")

    return Exigencias(
        categoria=categoria,
        potencia_mw=potencia_mw,
        tension_kv=tension_kv,
        tecnologia=tecnologia,
        requisitos=requisitos,
        con_capex=con_capex,
        escalones=escalones_que_cruza(potencia_mw, peninsular),
        norma_de=norma_de,
        cumple_rfg=True,
        # El DCC excluye el almacenamiento expresamente, y la generación nunca estuvo
        # dentro: ninguna de las dos cumple el código de demanda.
        cumple_dcc=False,
        exento_de_certificaciones=(
            bool(alm["exento_de_certificaciones"]) if es_almacenamiento else False
        ),
        nota_almacenamiento=alm["nota"] if es_almacenamiento else "",
    )


def exigencias_de_demanda(potencia_mw: float) -> ExigenciasDeDemanda:
    """Lo que se le exige a un consumo: otro reglamento y sin clasificación por letras."""
    d = _catalogo()["demanda"]
    return ExigenciasDeDemanda(
        potencia_mw=potencia_mw,
        afeccion_significativa=potencia_mw >= d["umbral_afeccion_significativa_mw"],
        factor_de_potencia=d["factor_de_potencia"],
        norma=d["norma"],
        articulo=d["articulo"],
    )
