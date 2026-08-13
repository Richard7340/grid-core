"""Traducción de las filas de un CSV a entidades del dominio.

Cada distribuidora aporta solo su mapeo declarativo. La lógica es común, así que
añadir una distribuidora nueva es añadir una entrada a MAPEOS.
"""

import re
from dataclasses import dataclass, field

from grid_core.dominio import Capacidad, Subestacion
from grid_core.ingesta.csv_distribuidora import numero
from grid_core.ingesta.husos import deducir_huso


@dataclass
class Mapeo:
    """Qué columna normalizada corresponde a cada campo, para una distribuidora."""

    gestor: str
    codigo: str
    nombre: str
    provincia: str
    municipio: str
    tension: str
    utm_x: str
    utm_y: str
    nudo_rdt: str
    disponible: str
    ocupada: str
    comprometida: str
    pendientes: str
    ccaa: str | None = None


MAPEOS = {
    "R1-299": Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia_2",  # la primera "Provincia" es el código INE
        municipio="municipio_2",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        nudo_rdt="nudo_afeccion_rdt",
        disponible="capacidad_disponible_mw",
        ocupada="capacidad_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_admitida_y_no_resuelta_mw",
        ccaa="comunidad_autonoma",
    ),
    "R1-002": Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        nudo_rdt="nudo_afeccion_rdt",
        disponible="capacidad_disponible_mw",
        ocupada="capacidad_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_admitida_y_no_resuelta_mw",
    ),
}


@dataclass
class LoteIngesta:
    subestaciones: list[Subestacion] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)
    sin_ubicar: int = 0
    sin_codigo: int = 0


def _limpiar_ccaa(valor: str | None) -> str | None:
    """El fichero de e-distribución trae '01 - Andalucía'."""
    if not valor:
        return None
    return re.sub(r"^\s*\d+\s*-\s*", "", valor).strip() or None


def identificador(gestor: str, codigo: str) -> str:
    """R1-299 + 58038225 → R1299_58038225. Es lo único estable en todos los ficheros."""
    return f"{gestor.replace('-', '')}_{codigo}"


def filas_a_dominio(filas: list[dict], mapeo: Mapeo, periodo: str, servicio: str) -> LoteIngesta:
    lote = LoteIngesta()

    for fila in filas:
        gestor = (fila.get(mapeo.gestor) or "").strip()
        codigo = (fila.get(mapeo.codigo) or "").strip()
        if not gestor or not codigo:
            lote.sin_codigo += 1
            continue

        sub_id = identificador(gestor, codigo)
        provincia = (fila.get(mapeo.provincia) or "").strip() or None

        huso, lon, lat = deducir_huso(
            numero(fila.get(mapeo.utm_x)), numero(fila.get(mapeo.utm_y)), provincia
        )
        if huso is None:
            lote.sin_ubicar += 1

        lote.subestaciones.append(
            Subestacion(
                id=sub_id,
                distribuidora=gestor,
                codigo=codigo,
                nombre=(fila.get(mapeo.nombre) or "").strip() or sub_id,
                tension_kv=numero(fila.get(mapeo.tension)),
                municipio=(fila.get(mapeo.municipio) or "").strip() or None,
                provincia=provincia,
                ccaa=_limpiar_ccaa(fila.get(mapeo.ccaa)) if mapeo.ccaa else None,
                nudo_rdt_declarado=(fila.get(mapeo.nudo_rdt) or "").strip() or None,
                lat=lat,
                lon=lon,
                utm_x=numero(fila.get(mapeo.utm_x)),
                utm_y=numero(fila.get(mapeo.utm_y)),
                huso_utm=huso,
            )
        )

        lote.capacidades.append(
            Capacidad(
                entidad_id=sub_id,
                entidad_tipo="rdd",
                periodo=periodo,
                servicio=servicio,
                disponible_mw=numero(fila.get(mapeo.disponible)),
                ocupada_mw=numero(fila.get(mapeo.ocupada)),
                comprometida_mw=numero(fila.get(mapeo.comprometida)),
                pendientes_mw=numero(fila.get(mapeo.pendientes)),
            )
        )

    return lote
