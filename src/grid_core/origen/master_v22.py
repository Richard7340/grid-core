"""Lectura del master JSON v2.2 del proyecto capacidad_REE.

OJO: el README de aquel proyecto describe el esquema v2.0. El real es el v2.2:
la capacidad cuelga de capacidad.rdd.generacion[periodo], no de capacidad.generacion.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from grid_core.dominio import (
    PATRON_PERIODO,
    Capacidad,
    CapacidadRdt,
    MargenCriterioRdt,
    NudoRdt,
    Subestacion,
)

SERVICIOS = {"generacion": "gen", "demanda": "dem"}

# Los dos servicios que REE reconoce en los nudos de transporte. El almacenamiento
# es de pleno derecho, no una variante de la generación: por eso tiene su propio
# margen, su propia capacidad otorgada y su propio criterio limitante.
SERVICIOS_RDT = ("generacion", "almacenamiento")


@dataclass
class LoteMaster:
    subestaciones: list[Subestacion] = field(default_factory=list)
    nudos: list[NudoRdt] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)
    capacidades_rdt: list[CapacidadRdt] = field(default_factory=list)
    criterios_rdt: list[MargenCriterioRdt] = field(default_factory=list)
    nudo_de_subestacion: dict[str, str] = field(default_factory=dict)
    subestaciones_reclamadas_por_varios: set[str] = field(default_factory=set)
    """Subestaciones que más de un nudo de transporte dice tener colgando.

    No se enlazan a ninguno. Con un diccionario ganaba el último nudo leído y el
    resultado dependía del orden del fichero, que es la peor clase de error: el que
    cambia solo y nunca avisa.
    """
    """De qué nudo de transporte cuelga cada subestación, según el propio nudo.

    El master declara el enlace por los dos lados: la subestación nombra su nudo en
    `transporte.nudo_rdt`, y el nudo lista las suyas en `subestaciones_conectadas`.
    Ninguno de los dos está completo, así que hacen falta ambos.
    """
    nudos_con_capacidad_no_interpretada: int = 0
    """Nudos de REE que traen capacidad en un esquema que este lector no entiende.

    Los nudos de transporte no usan el modelo de las distribuidoras
    (disponible / ocupada / comprometida / pendientes) sino el suyo propio:
    `capacidad[periodo][servicio]` con `mges_rdt`, `mpe_rdt`, `margen_total`,
    `otorgada`, `en_curso` y `criterio_limitante`, y con el almacenamiento como
    servicio de pleno derecho junto a la generación. Ya se interpreta (ver
    `_capacidad_rdt_de`), así que este contador queda como alarma para esquemas
    futuros que aún no conozcamos: un silencio se confunde con un cero, y un cero
    en capacidad de transporte es una decisión de inversión equivocada.
    """


def _a_float(valor) -> float | None:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _capacidades_de(bloque: dict, entidad_id: str, entidad_tipo: str) -> list[Capacidad]:
    salida = []
    for nombre_origen, servicio in SERVICIOS.items():
        for periodo, datos in (bloque.get(nombre_origen) or {}).items():
            salida.append(
                Capacidad(
                    entidad_id=entidad_id,
                    entidad_tipo=entidad_tipo,
                    periodo=periodo,
                    servicio=servicio,
                    disponible_mw=_a_float(datos.get("disponible_mw")),
                    ocupada_mw=_a_float(datos.get("ocupada_mw")),
                    comprometida_mw=_a_float(datos.get("comprometida_mw")),
                    pendientes_mw=_a_float(datos.get("solicitudes_pendientes_mw")),
                )
            )
    return salida


def _capacidad_rdt_de(
    bloque_capacidad: dict, nudo_id: str
) -> tuple[list[CapacidadRdt], list[MargenCriterioRdt]]:
    """Lee la capacidad de un nudo de transporte en el esquema propio de REE.

    `bloque_capacidad` es `capacidad[periodo]`, ya sin traducir: generación y
    almacenamiento son servicios independientes, cada uno con su margen, su
    criterio limitante y su capacidad libre en RDT y RDD.
    """
    capacidades = []
    criterios = []
    for periodo, datos in (bloque_capacidad or {}).items():
        if not re.match(PATRON_PERIODO, periodo):
            # No es un esquema de periodo reconocible (p. ej. una clave como
            # "generacion" en vez de "2025-12"): lo cuenta la alarma, no revienta.
            continue
        margen_total = datos.get("margen_total") or {}
        criterio_limitante = datos.get("criterio_limitante") or {}
        otorgada = datos.get("otorgada") or {}
        en_curso = datos.get("en_curso") or {}

        for servicio in SERVICIOS_RDT:
            libre = datos.get(servicio) or {}
            capacidades.append(
                CapacidadRdt(
                    nudo_id=nudo_id,
                    periodo=periodo,
                    servicio=servicio,
                    margen_mges_mw=_a_float(margen_total.get(f"{servicio}_mges")),
                    margen_mpe_mw=_a_float(margen_total.get(f"{servicio}_mpe")),
                    limitante_mges=criterio_limitante.get(f"{servicio}_mges") or None,
                    limitante_mpe=criterio_limitante.get(f"{servicio}_mpe") or None,
                    otorgada_mw=_a_float(otorgada.get(servicio)),
                    en_curso_mw=_a_float(en_curso.get(servicio)),
                    libre_rdt_mges_mw=_a_float(libre.get("mges_rdt")),
                    libre_rdt_mpe_mw=_a_float(libre.get("mpe_rdt")),
                    libre_rdd_mges_mw=_a_float(libre.get("mges_rdd")),
                    libre_rdd_mpe_mw=_a_float(libre.get("mpe_rdd")),
                )
            )

        criterios_datos = datos.get("criterios") or {}
        criterios.append(
            MargenCriterioRdt(
                nudo_id=nudo_id,
                periodo=periodo,
                wscr_mw=_a_float(criterios_datos.get("wscr_margen")),
                estatico_generacion_mw=_a_float(criterios_datos.get("estatico_gen_margen")),
                estatico_almacenamiento_mw=_a_float(criterios_datos.get("estatico_alm_margen")),
                dinamico_mw=_a_float(criterios_datos.get("dinamico_margen")),
            )
        )

    return capacidades, criterios


# Tensiones normalizadas de la red española en las que REE nombra sus nudos. La lista es
# cerrada a propósito: sirve para no confundir un número cualquiera del nombre con una
# tensión, porque una tensión inventada atraviesa los umbrales de los códigos de red sin
# que nadie la mire, mientras que un hueco se ve.
TENSIONES_DE_RED_KV = frozenset({30.0, 45.0, 66.0, 110.0, 132.0, 220.0, 400.0})


def _tension_del_nombre(nombre: str) -> float | None:
    """REE nombra sus nudos «SITIO 220»: la tensión va dentro del nombre, no en un campo."""
    cola = nombre.rsplit(" ", 1)[-1].replace(",", ".")
    try:
        valor = float(cola)
    except ValueError:
        return None
    return valor if valor in TENSIONES_DE_RED_KV else None


def _procedencia_coordenada(fuente: str | None) -> dict:
    """Traduce el `coord_source` del master a origen y número de muestras.

    El master codifica dos cosas distintas en una cadena: `gridkit` es un punto tomado
    de OpenStreetMap, y `rdd_centroid_N` es el promedio de las N subestaciones de
    distribución que cuelgan del nudo. Con N=1 el promedio ES la subestación; con N=88
    no es ningún sitio real.
    """
    if not fuente:
        return {}
    if fuente.startswith("rdd_centroid_"):
        cola = fuente.removeprefix("rdd_centroid_")
        return {
            "coord_origen": "centroide_rdd",
            "coord_muestras": int(cola) if cola.isdigit() else None,
        }
    # gridkit da la posición de un elemento concreto del mapa, no un promedio.
    return {"coord_origen": fuente, "coord_muestras": 1}


def leer_master(ruta: Path) -> LoteMaster:
    """Lee el master v2.2 y devuelve entidades del dominio."""
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    lote = LoteMaster()

    for clave, nudo in (datos.get("nudos_rdt") or {}).items():
        ubicacion = nudo.get("ubicacion") or {}
        lote.nudos.append(
            NudoRdt(
                id=clave,
                nombre=nudo.get("nombre") or clave,
                tension_kv=_a_float(nudo.get("tension_kv")) or _tension_del_nombre(clave),
                ccaa=nudo.get("ccaa") or None,
                lat=_a_float(ubicacion.get("lat")),
                lon=_a_float(ubicacion.get("lon")),
                **_procedencia_coordenada(ubicacion.get("coord_source")),
            )
        )
        for sub_id in nudo.get("subestaciones_conectadas") or []:
            if sub_id in lote.subestaciones_reclamadas_por_varios:
                continue
            previo = lote.nudo_de_subestacion.get(sub_id)
            if previo is None:
                lote.nudo_de_subestacion[sub_id] = clave
            elif previo != clave:
                del lote.nudo_de_subestacion[sub_id]
                lote.subestaciones_reclamadas_por_varios.add(sub_id)

        bloque = nudo.get("capacidad") or {}
        capacidades_rdt, criterios_rdt = _capacidad_rdt_de(bloque, clave)
        if bloque and not capacidades_rdt:
            lote.nudos_con_capacidad_no_interpretada += 1
        lote.capacidades_rdt.extend(capacidades_rdt)
        lote.criterios_rdt.extend(criterios_rdt)

    for clave, sub in (datos.get("subestaciones") or {}).items():
        ubicacion = sub.get("ubicacion") or {}
        wgs84 = ubicacion.get("wgs84") or {}
        detalle = sub.get("subestacion") or {}
        transporte = sub.get("transporte") or {}
        distribuidora = (sub.get("distribuidora") or {}).get("codigo") or "desconocida"

        lote.subestaciones.append(
            Subestacion(
                id=clave,
                distribuidora=distribuidora,
                codigo=detalle.get("codigo") or None,
                nombre=detalle.get("nombre") or clave,
                tension_kv=_a_float(detalle.get("tension_kv")),
                municipio=ubicacion.get("municipio") or None,
                provincia=ubicacion.get("provincia") or None,
                ccaa=ubicacion.get("ccaa") or None,
                nudo_rdt_id=transporte.get("nudo_rdt") or None,
                nudo_rdt_declarado=transporte.get("nudo_rdt") or None,
                lat=_a_float(wgs84.get("lat")),
                lon=_a_float(wgs84.get("lon")),
                utm_x=_a_float(ubicacion.get("utm_x")),
                utm_y=_a_float(ubicacion.get("utm_y")),
                huso_utm=int(ubicacion["huso_utm"]) if ubicacion.get("huso_utm") else None,
            )
        )
        lote.capacidades.extend(
            _capacidades_de((sub.get("capacidad") or {}).get("rdd") or {}, clave, "rdd")
        )

    return lote
