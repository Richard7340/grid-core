"""Migración del master v2.2 a PostGIS, reparando los huecos conocidos."""

from dataclasses import dataclass
from pathlib import Path

from grid_core.calidad.boletin import Boletin, emitir_boletin
from grid_core.calidad.ccaa import ccaa_de_provincia
from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84
from grid_core.origen.master_v22 import leer_master
from grid_core.repositorio import guardar_capacidad, guardar_nudos, guardar_subestaciones


@dataclass
class Resumen:
    subestaciones: int
    nudos: int
    capacidades: int
    coordenadas_reparadas: int
    ccaa_reparadas: int
    boletin: Boletin


def migrar(conn, ruta_master: Path, rehacer: bool = False) -> Resumen:
    lote = leer_master(ruta_master)

    coords_reparadas = 0
    ccaa_reparadas = 0

    for sub in lote.subestaciones:
        if not sub.tiene_coordenadas and sub.utm_x and sub.utm_y and sub.huso_utm:
            try:
                sub.lon, sub.lat = utm_a_wgs84(sub.utm_x, sub.utm_y, sub.huso_utm)
                coords_reparadas += 1
            except HusoDesconocido:
                pass

        if not sub.ccaa:
            resuelta = ccaa_de_provincia(sub.provincia)
            if resuelta:
                sub.ccaa = resuelta
                ccaa_reparadas += 1

    guardar_nudos(conn, lote.nudos)
    guardar_subestaciones(conn, lote.subestaciones)
    guardar_capacidad(conn, lote.capacidades, rehacer=rehacer)

    return Resumen(
        subestaciones=len(lote.subestaciones),
        nudos=len(lote.nudos),
        capacidades=len(lote.capacidades),
        coordenadas_reparadas=coords_reparadas,
        ccaa_reparadas=ccaa_reparadas,
        boletin=emitir_boletin(conn),
    )
