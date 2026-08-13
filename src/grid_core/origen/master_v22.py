"""Lectura del master JSON v2.2 del proyecto capacidad_REE.

OJO: el README de aquel proyecto describe el esquema v2.0. El real es el v2.2:
la capacidad cuelga de capacidad.rdd.generacion[periodo], no de capacidad.generacion.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from grid_core.dominio import Capacidad, NudoRdt, Subestacion

SERVICIOS = {"generacion": "gen", "demanda": "dem"}


@dataclass
class LoteMaster:
    subestaciones: list[Subestacion] = field(default_factory=list)
    nudos: list[NudoRdt] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)
    nudos_con_capacidad_no_interpretada: int = 0
    """Nudos de REE que traen capacidad en un esquema que este lector no entiende.

    Los nudos de transporte no usan el modelo de las distribuidoras
    (disponible / ocupada / comprometida / pendientes) sino el suyo propio:
    `capacidad[periodo][servicio]` con `mges_rdt`, `mpe_rdt`, `margen_total`,
    `otorgada`, `en_curso` y `criterio_limitante`, y con el almacenamiento como
    servicio de pleno derecho junto a la generación.

    Traducirlo a la fuerza al molde de distribución perdería justo lo que hace
    valioso ese dato, así que de momento no se traduce: se CUENTA. Un silencio se
    confunde con un cero, y un cero en capacidad de transporte es una decisión de
    inversión equivocada.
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


def leer_master(ruta: Path) -> LoteMaster:
    """Lee el master v2.2 y devuelve entidades del dominio."""
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    lote = LoteMaster()

    for clave, nudo in (datos.get("nudos_rdt") or {}).items():
        lote.nudos.append(
            NudoRdt(
                id=clave,
                nombre=nudo.get("nombre") or clave,
                tension_kv=_a_float(nudo.get("tension_kv")),
                ccaa=nudo.get("ccaa") or None,
            )
        )
        bloque = nudo.get("capacidad") or {}
        leidas = _capacidades_de(bloque, clave, "rdt")
        if bloque and not leidas:
            lote.nudos_con_capacidad_no_interpretada += 1
        lote.capacidades.extend(leidas)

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
