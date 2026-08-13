"""Emparejar lo que llega cada mes con lo que ya está en la base.

El master de origen y los ficheros mensuales usan claves distintas para la misma
subestación. El puente es (distribuidora, código). Sin esto, cada ingesta duplicaría
la red entera y el histórico dejaría de tener sentido.
"""

from dataclasses import dataclass, field

from grid_core.dominio import Capacidad, Subestacion


@dataclass
class Reconciliacion:
    subestaciones: list[Subestacion] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)
    emparejadas: int = 0
    nuevas: int = 0


def _ya_en_la_base(conn, distribuidora: str) -> dict[str, str]:
    """Devuelve {código: id existente} para una distribuidora."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT codigo, id FROM red.subestacion "
            "WHERE distribuidora = %s AND codigo IS NOT NULL",
            (distribuidora,),
        )
        return {fila[0]: fila[1] for fila in cur.fetchall()}


def reconciliar(
    conn,
    subestaciones: list[Subestacion],
    capacidades: list[Capacidad] | None = None,
) -> Reconciliacion:
    resultado = Reconciliacion()
    equivalencias: dict[str, str] = {}
    cache: dict[str, dict[str, str]] = {}

    for sub in subestaciones:
        if sub.distribuidora not in cache:
            cache[sub.distribuidora] = _ya_en_la_base(conn, sub.distribuidora)
        existentes = cache[sub.distribuidora]

        id_existente = existentes.get(sub.codigo or "")
        if id_existente and id_existente != sub.id:
            equivalencias[sub.id] = id_existente
            sub.id = id_existente
            resultado.emparejadas += 1
        elif id_existente:
            resultado.emparejadas += 1
        else:
            resultado.nuevas += 1

        resultado.subestaciones.append(sub)

    for cap in capacidades or []:
        if cap.entidad_id in equivalencias:
            cap.entidad_id = equivalencias[cap.entidad_id]
        resultado.capacidades.append(cap)

    return resultado
