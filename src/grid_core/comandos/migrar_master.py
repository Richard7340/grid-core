"""Migración del master v2.2 a PostGIS, reparando los huecos conocidos."""

from dataclasses import dataclass
from pathlib import Path

from grid_core.calidad.boletin import Boletin, emitir_boletin
from grid_core.calidad.ccaa import ccaa_de_provincia
from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84
from grid_core.ingesta.descarga import huella
from grid_core.ingesta.registro import anotar_carga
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
    # Enlaces subestación→nudo que solo declara el nudo, no la subestación.
    enlaces_recuperados: int
    # Subestaciones que un nudo reclama y que declaran colgar de otro distinto.
    enlaces_en_conflicto: int
    nudos_sin_capacidad_leida: int
    boletin: Boletin


def _anotar_carga_del_master(conn, ruta_master: Path, lote, servicio: str) -> int:
    """Deja constancia de qué fichero master originó estas filas, y con qué huella."""
    if servicio == "entidades":
        filas = len(lote.subestaciones) + len(lote.nudos)
        periodos = set()
    else:
        origen = lote.capacidades if servicio == "rdd" else lote.capacidades_rdt
        filas = len(origen)
        periodos = {c.periodo for c in origen}
    return anotar_carga(
        conn, fuente="master", periodo=max(periodos) if periodos else "desconocido",
        servicio=servicio, fichero=ruta_master.name,
        sha256=huella(ruta_master.read_bytes()), filas=filas, estado="ok",
    )


def migrar(
    conn, ruta_master: Path, rehacer: bool = False, solo_entidades: bool = False
) -> Resumen:
    """Carga el master en PostGIS.

    Con `solo_entidades` se actualizan nudos y subestaciones (ubicación, enlaces,
    comunidad) sin tocar el histórico de capacidad, que es inmutable. Es lo que hace
    falta para reparar coordenadas sin tener que reescribir meses ya cerrados.
    """
    lote = leer_master(ruta_master)

    coords_reparadas = 0
    coords_sin_reparar = 0
    ccaa_reparadas = 0
    huerfanas = 0
    enlaces_recuperados = 0
    enlaces_en_conflicto = 0

    # Los nudos que de verdad existen. La distribuidora nombra nudos de transporte que
    # REE no publica en `nudos_rdt`, y la clave ajena los rechaza. El nombre declarado
    # se conserva en `nudo_rdt_declarado`, así que soltar el enlace no pierde nada.
    nudos_conocidos = {n.id for n in lote.nudos}

    for sub in lote.subestaciones:
        if sub.nudo_rdt_id and sub.nudo_rdt_id not in nudos_conocidos:
            sub.nudo_rdt_id = None
            huerfanas += 1

        # La subestación no dice de qué nudo cuelga, pero un nudo la reclama como suya.
        # Es el caso mayoritario: sin mirar este lado, la cadena queda rota para la
        # mayor parte de la red.
        reclamado = lote.nudo_de_subestacion.get(sub.id)
        if not sub.nudo_rdt_id:
            if reclamado in nudos_conocidos:
                sub.nudo_rdt_id = reclamado
                enlaces_recuperados += 1
        elif reclamado and reclamado != sub.nudo_rdt_id:
            # Los dos lados se contradicen. Se respeta el de la subestación, que lo
            # publica quien la opera, y se cuenta el desacuerdo para poder auditarlo.
            enlaces_en_conflicto += 1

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

    # Las entidades tambien llevan su procedencia, no solo la capacidad: la coordenada de
    # una subestacion decide donde se dibuja el anillo y su enlace decide de que nudo se
    # lee el margen. Sin saber de que fichero salio, ninguna de las dos se puede contrastar.
    carga_entidades = _anotar_carga_del_master(conn, ruta_master, lote, servicio="entidades")
    guardar_nudos(conn, lote.nudos, carga_id=carga_entidades)
    guardar_subestaciones(conn, lote.subestaciones, carga_id=carga_entidades)
    if solo_entidades:
        filas_capacidad = 0
        filas_capacidad_rdt = 0
    else:
        # El master es dato de segunda mano: su capacidad no se bajó de REE ni de la
        # distribuidora, viene de un JSON armado antes. Queda registrado como fuente
        # propia para que esas filas no se confundan con las descargadas del original.
        carga_id = _anotar_carga_del_master(conn, ruta_master, lote, servicio="rdd")
        guardar_capacidad(conn, lote.capacidades, carga_id=carga_id, rehacer=rehacer)
        filas_capacidad = len(lote.capacidades)
        carga_rdt = _anotar_carga_del_master(conn, ruta_master, lote, servicio="rdt")
        filas_capacidad_rdt = guardar_capacidad_rdt(
            conn, lote.capacidades_rdt, carga_id=carga_rdt
        )
        guardar_criterios_rdt(conn, lote.criterios_rdt, carga_id=carga_rdt)

    return Resumen(
        subestaciones=len(lote.subestaciones),
        nudos=len(lote.nudos),
        capacidades=filas_capacidad,
        capacidades_rdt=filas_capacidad_rdt,
        coordenadas_reparadas=coords_reparadas,
        coordenadas_sin_reparar=coords_sin_reparar,
        ccaa_reparadas=ccaa_reparadas,
        referencias_huerfanas=huerfanas,
        enlaces_recuperados=enlaces_recuperados,
        enlaces_en_conflicto=enlaces_en_conflicto,
        nudos_sin_capacidad_leida=lote.nudos_con_capacidad_no_interpretada,
        boletin=emitir_boletin(conn),
    )
