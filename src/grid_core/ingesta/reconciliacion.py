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
    ambiguas: int = 0
    """Entrantes cuyo código existe en la base con VARIOS identificadores y no se pudo
    decidir cuál era. No se adivina: entran con su propio id y se cuentan aquí."""


def _clave_nombre(nombre: str | None, tension: float | None) -> tuple[str, int | None]:
    """(nombre en mayúsculas y sin espacios extra, tensión redondeada).

    Es la misma disciplina que el id ya usa con la tensión: sin ella, AGUADULC a 20 kV
    y a 66 kV se confundirían entre sí.
    """
    normalizado = " ".join((nombre or "").strip().upper().split())
    return (normalizado, int(round(tension)) if tension is not None else None)


@dataclass
class _Existente:
    ids: set[str] = field(default_factory=set)
    por_codigo: dict[str, list[str]] = field(default_factory=dict)
    por_nombre: dict[tuple[str, int | None], list[str]] = field(default_factory=dict)


def _ya_en_la_base(conn, distribuidora: str) -> _Existente:
    """Lo que la base ya tiene de esta distribuidora: sus ids y sus códigos.

    Un mismo código puede tener VARIOS ids, uno por nivel de tensión (AGUADULC existe
    a 20 kV y a 66 kV). Por eso el índice por código guarda listas: quedarse con uno
    solo, como se hacía antes, dependía del orden que devolviera la base y podía
    asignar la tensión equivocada.
    """
    existente = _Existente()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, codigo, nombre, tension_kv FROM red.subestacion "
            "WHERE distribuidora = %s ORDER BY id",
            (distribuidora,),
        )
        for id_, codigo, nombre, tension in cur.fetchall():
            existente.ids.add(id_)
            if codigo:
                existente.por_codigo.setdefault(codigo, []).append(id_)
            clave = _clave_nombre(nombre, float(tension) if tension is not None else None)
            existente.por_nombre.setdefault(clave, []).append(id_)
    return existente


def reconciliar(
    conn,
    subestaciones: list[Subestacion],
    capacidades: list[Capacidad] | None = None,
) -> Reconciliacion:
    resultado = Reconciliacion()
    equivalencias: dict[str, str] = {}
    cache: dict[str, _Existente] = {}

    # Un id que el propio lote ya trae no puede ser además el destino de otra fila.
    # SORBAS llega a 132 kV y a 25 kV y la base solo la tenía a 132: sin esto, la de
    # 25 se reetiquetaba como la de 132 y una pisaba a la otra al guardar. Se mira el
    # lote entero de antemano para que el resultado no dependa del orden de las filas.
    del_lote = {sub.id for sub in subestaciones}

    for sub in subestaciones:
        if sub.distribuidora not in cache:
            cache[sub.distribuidora] = _ya_en_la_base(conn, sub.distribuidora)
        existente = cache[sub.distribuidora]

        # 1) Si su identificador ya existe tal cual, no hay nada que reconciliar.
        if sub.id in existente.ids:
            resultado.emparejadas += 1

        else:
            candidatos = [
                id_
                for id_ in existente.por_codigo.get(sub.codigo or "", [])
                if id_ not in del_lote
            ]
            if len(candidatos) == 1:
                # 2) Un único candidato por código: es la misma subestación con otra clave.
                equivalencias[sub.id] = candidatos[0]
                sub.id = candidatos[0]
                resultado.emparejadas += 1
            elif len(candidatos) > 1:
                # 3) Varios candidatos y ninguno coincide: no se adivina.
                resultado.ambiguas += 1
            else:
                resultado.nuevas += 1

        resultado.subestaciones.append(sub)

    for cap in capacidades or []:
        if cap.entidad_id in equivalencias:
            cap.entidad_id = equivalencias[cap.entidad_id]
        resultado.capacidades.append(cap)

    return resultado


def reconciliar_por_nombre(
    conn,
    subestaciones: list[Subestacion],
    capacidades: list[Capacidad] | None = None,
) -> Reconciliacion:
    """Empareja por (distribuidora, nombre, tensión) en vez de por código.

    La CNMC no publica el código de la subestación: su campo SUBESTACION trae el
    nombre. Emparejar por código generaría siempre subestaciones "nuevas" que en
    realidad ya tenemos. Misma disciplina que `reconciliar`: si el id ya existe tal
    cual, no se toca; un único candidato empareja; varios candidatos no se adivinan.
    """
    resultado = Reconciliacion()
    equivalencias: dict[str, str] = {}
    cache: dict[str, _Existente] = {}

    del_lote = {sub.id for sub in subestaciones}

    for sub in subestaciones:
        if sub.distribuidora not in cache:
            cache[sub.distribuidora] = _ya_en_la_base(conn, sub.distribuidora)
        existente = cache[sub.distribuidora]

        if sub.id in existente.ids:
            resultado.emparejadas += 1
        else:
            clave = _clave_nombre(sub.nombre, sub.tension_kv)
            candidatos = [
                id_ for id_ in existente.por_nombre.get(clave, []) if id_ not in del_lote
            ]
            if len(candidatos) == 1:
                equivalencias[sub.id] = candidatos[0]
                sub.id = candidatos[0]
                resultado.emparejadas += 1
            elif len(candidatos) > 1:
                resultado.ambiguas += 1
            else:
                resultado.nuevas += 1

        resultado.subestaciones.append(sub)

    for cap in capacidades or []:
        if cap.entidad_id in equivalencias:
            cap.entidad_id = equivalencias[cap.entidad_id]
        resultado.capacidades.append(cap)

    return resultado
