"""Migración del master v2.2 a PostGIS, reparando los huecos conocidos."""

from dataclasses import dataclass
from pathlib import Path

from grid_core.calidad.boletin import Boletin, emitir_boletin
from grid_core.calidad.ccaa import ccaa_de_provincia
from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84
from grid_core.origen.master_v22 import leer_master
from grid_core.repositorio import (
    guardar_capacidad,
    guardar_capacidad_rdt,
    guardar_criterios_rdt,
    guardar_nudos,
    guardar_subestaciones,
)


@dataclass
class Resumen:
    subestaciones: int
    nudos: int
    capacidades: int
    capacidades_rdt: int
    coordenadas_reparadas: int
    # Las que NO se pudieron reparar porque su huso UTM es desconocido. Antes se tragaban
    # con un `pass` y la subestación se quedaba sin coordenadas sin que nadie se enterase:
    # el mismo patrón que perdió cuatro provincias en el ATOM y 197 nudos en el cruce de
    # comunidades. Un dato que se cae en silencio es el modo de fallo más caro que tiene
    # un sistema como este.
    coordenadas_sin_reparar: int
    ccaa_reparadas: int
    referencias_huerfanas: int
    nudos_sin_capacidad_leida: int
    boletin: Boletin


def migrar(conn, ruta_master: Path, rehacer: bool = False) -> Resumen:
    lote = leer_master(ruta_master)

    coords_reparadas = 0
    coords_sin_reparar = 0
    ccaa_reparadas = 0
    huerfanas = 0

    # Los nudos que de verdad existen. La distribuidora nombra nudos de transporte que
    # REE no publica en `nudos_rdt`, y la clave ajena los rechaza. El nombre declarado
    # se conserva en `nudo_rdt_declarado`, así que soltar el enlace no pierde nada.
    nudos_conocidos = {n.id for n in lote.nudos}

    for sub in lote.subestaciones:
        if sub.nudo_rdt_id and sub.nudo_rdt_id not in nudos_conocidos:
            sub.nudo_rdt_id = None
            huerfanas += 1

        if not sub.tiene_coordenadas and sub.utm_x and sub.utm_y and sub.huso_utm:
            try:
                sub.lon, sub.lat = utm_a_wgs84(sub.utm_x, sub.utm_y, sub.huso_utm)
                coords_reparadas += 1
            except HusoDesconocido:
                # No se puede convertir, pero SÍ se puede contar: la subestación se queda
                # sin coordenadas y quien lea el resumen tiene que saberlo.
                coords_sin_reparar += 1

        if not sub.ccaa:
            resuelta = ccaa_de_provincia(sub.provincia)
            if resuelta:
                sub.ccaa = resuelta
                ccaa_reparadas += 1

    guardar_nudos(conn, lote.nudos)
    guardar_subestaciones(conn, lote.subestaciones)
    guardar_capacidad(conn, lote.capacidades, rehacer=rehacer)
    filas_capacidad_rdt = guardar_capacidad_rdt(conn, lote.capacidades_rdt)
    guardar_criterios_rdt(conn, lote.criterios_rdt)

    return Resumen(
        subestaciones=len(lote.subestaciones),
        nudos=len(lote.nudos),
        capacidades=len(lote.capacidades),
        capacidades_rdt=filas_capacidad_rdt,
        coordenadas_reparadas=coords_reparadas,
        coordenadas_sin_reparar=coords_sin_reparar,
        ccaa_reparadas=ccaa_reparadas,
        referencias_huerfanas=huerfanas,
        nudos_sin_capacidad_leida=lote.nudos_con_capacidad_no_interpretada,
        boletin=emitir_boletin(conn),
    )
