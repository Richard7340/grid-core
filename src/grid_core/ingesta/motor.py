"""El motor de ingesta: lo común a todas las distribuidoras.

descubrir → descargar → leer → validar → reconciliar → cargar → dejar constancia.
Los conectores solo declaran sus páginas y su mapeo.
"""

import tempfile
from dataclasses import dataclass
from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv
from grid_core.ingesta.descarga import huella
from grid_core.ingesta.fuentes import Fuente
from grid_core.ingesta.mapeo import MAPEOS, Mapeo, filas_a_dominio
from grid_core.ingesta.reconciliacion import reconciliar
from grid_core.ingesta.registro import anotar_carga, ultima_carga
from grid_core.ingesta.validacion import LoteInvalido, validar
from grid_core.repositorio import PeriodoYaCargado, guardar_capacidad, guardar_subestaciones

COLUMNAS_OBLIGATORIAS = ("gestor", "codigo", "disponible")


@dataclass
class ResumenIngesta:
    fuente: str
    periodo: str
    servicio: str
    subestaciones: int = 0
    capacidades: int = 0
    sin_ubicar: int = 0
    emparejadas: int = 0
    nuevas: int = 0
    ambiguas: int = 0
    estado: str = "ok"
    incidencias: list[str] | None = None


def _columnas_ausentes(filas: list[dict], mapeo: Mapeo) -> list[str]:
    if not filas:
        return []
    presentes = set(filas[0])
    return [
        getattr(mapeo, campo)
        for campo in COLUMNAS_OBLIGATORIAS
        if getattr(mapeo, campo) not in presentes
    ]


def _filas_del_mes_anterior(conn, fuente: str, servicio: str) -> int | None:
    anterior = ultima_carga(conn, fuente, servicio)
    return anterior["filas"] if anterior else None


def ingerir_fichero(
    conn,
    fuente: Fuente,
    contenido: bytes,
    nombre_fichero: str,
    periodo: str,
    servicio: str,
) -> ResumenIngesta:
    """Mete un fichero ya descargado en la base, con todas las comprobaciones."""
    resumen = ResumenIngesta(fuente=fuente.codigo, periodo=periodo, servicio=servicio)
    incidencias: list[str] = []
    mapeo = MAPEOS[(fuente.codigo, servicio)]

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as temporal:
        temporal.write(contenido)
        ruta = Path(temporal.name)

    try:
        filas = leer_csv(ruta)
    finally:
        ruta.unlink(missing_ok=True)

    try:
        validar(
            filas=len(filas),
            filas_mes_anterior=_filas_del_mes_anterior(conn, fuente.codigo, servicio),
            columnas_ausentes=_columnas_ausentes(filas, mapeo),
        )
    except LoteInvalido as error:
        resumen.estado = "rechazado"
        resumen.incidencias = [str(error)]
        anotar_carga(
            conn, fuente=fuente.codigo, periodo=periodo, servicio=servicio, fichero=nombre_fichero,
            sha256=huella(contenido), filas=len(filas), estado="rechazado",
            incidencias=resumen.incidencias,
        )
        return resumen

    lote = filas_a_dominio(filas, mapeo, periodo=periodo, servicio=servicio)
    if lote.sin_ubicar:
        incidencias.append(f"{lote.sin_ubicar} filas sin poder ubicar geográficamente")
    if lote.sin_codigo:
        incidencias.append(f"{lote.sin_codigo} filas sin código de subestación")

    conciliado = reconciliar(conn, lote.subestaciones, lote.capacidades)
    if conciliado.ambiguas:
        incidencias.append(f"{conciliado.ambiguas} subestaciones de identidad ambigua")

    carga_id = anotar_carga(
        conn, fuente=fuente.codigo, periodo=periodo, servicio=servicio, fichero=nombre_fichero,
        sha256=huella(contenido), filas=len(filas), estado="ok", incidencias=incidencias,
    )

    guardar_subestaciones(conn, conciliado.subestaciones)
    # Sin rehacer: la protección del histórico ahora distingue por subestación,
    # así que dos distribuidoras del mismo mes no chocan y la garantía sigue viva.
    try:
        guardar_capacidad(conn, conciliado.capacidades, carga_id=carga_id)
    except PeriodoYaCargado as error:
        # Reencontrarse con un mes que ya está (el master trae periodos que la web
        # sigue publicando) no es un error: se respeta el histórico y se sigue. Lo que
        # no puede quedar es la constancia de 'ok' que se anotó unas líneas más arriba,
        # porque los pendientes se calculan leyendo ese registro y el mes quedaría
        # dado por bueno sin que hubiera entrado una sola fila.
        resumen.estado = "ya_cargado"
        resumen.incidencias = [str(error)]
        anotar_carga(
            conn, fuente=fuente.codigo, periodo=periodo, servicio=servicio,
            fichero=nombre_fichero, sha256=huella(contenido), filas=len(filas),
            estado="ya_cargado", incidencias=resumen.incidencias,
        )
        return resumen

    resumen.subestaciones = len(conciliado.subestaciones)
    resumen.capacidades = len(conciliado.capacidades)
    resumen.sin_ubicar = lote.sin_ubicar
    resumen.emparejadas = conciliado.emparejadas
    resumen.nuevas = conciliado.nuevas
    resumen.ambiguas = conciliado.ambiguas
    resumen.incidencias = incidencias
    return resumen
