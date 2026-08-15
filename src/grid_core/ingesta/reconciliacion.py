"""Emparejar lo que llega cada mes con lo que ya está en la base.

El master de origen y los ficheros mensuales usan claves distintas para la misma
subestación. El puente es (distribuidora, código). Sin esto, cada ingesta duplicaría
la red entera y el histórico dejaría de tener sentido.
"""

import re
from dataclasses import dataclass, field

from grid_core.calidad.ccaa import _normalizar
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
    por_metodo: dict[str, int] = field(
        default_factory=lambda: {"id": 0, "codigo": 0, "grupo": 0, "posicion": 0, "nombre": 0}
    )
    """Cuántas emparejó cada escalón de `reconciliar_en_cascada`. Solo lo rellena esa
    función; las demás lo dejan a cero. Es la trazabilidad que dice si fiarse del
    emparejamiento: si casi todo casó por id/código va sobre seguro, si casó por
    posición conviene revisarlo con más calma."""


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


def _redondear_tension(tension: float | None) -> int | None:
    return int(round(tension)) if tension is not None else None


def _clave_codigo(codigo: str | None, tension: float | None) -> tuple[str, int | None] | None:
    if not codigo:
        return None
    return (codigo, _redondear_tension(tension))


def _clave_posicion(
    lat: float | None, lon: float | None, tension: float | None
) -> tuple[float, float, int | None] | None:
    """A 4 decimales: unos once metros, que es tolerante al redondeo de la conversión
    UTM→lat/lon y sigue siendo específico de una única subestación."""
    if lat is None or lon is None:
        return None
    return (round(float(lat), 4), round(float(lon), 4), _redondear_tension(tension))


_PREFIJO_ST = re.compile(r"^st\s+")
# Tensión pegada al nombre en el master ("ABADIANO    132.00"): un número (con o sin
# decimales) al final de la cadena, con los espacios que lo separan del nombre.
_SUFIJO_NUMERO_PEGADO = re.compile(r"\s*\d+(?:[.,]\d+)?\s*$")


def _normalizar_nombre_cascada(nombre: str | None) -> str:
    """Sin tildes ni mayúsculas (vía `_normalizar`), sin el prefijo 'ST ' de la CNMC y
    sin la tensión que el master dejó pegada al nombre. Solo así "ABADIANO    132.00"
    (master) y "ST ABADIANO" (CNMC) llegan a la misma clave: "abadiano".
    """
    limpio = " ".join(_normalizar(nombre or "").split())
    limpio = _PREFIJO_ST.sub("", limpio)
    limpio = _SUFIJO_NUMERO_PEGADO.sub("", limpio)
    return limpio.strip()


def _clave_nombre_cascada(nombre: str | None, tension: float | None) -> tuple[str, int | None]:
    return (_normalizar_nombre_cascada(nombre), _redondear_tension(tension))


@dataclass
class _ExistenteCascada:
    ids: set[str] = field(default_factory=set)
    por_codigo: dict[tuple[str, int | None], list[str]] = field(default_factory=dict)
    por_posicion: dict[tuple[float, float, int | None], list[str]] = field(default_factory=dict)
    por_nombre: dict[tuple[str, int | None], list[str]] = field(default_factory=dict)


def _ya_en_la_base_cascada(conn, distribuidora: str) -> _ExistenteCascada:
    """Los cuatro índices de lo que ya hay en la base para esta distribuidora, uno por
    escalón de la cascada. Un solo recorrido de la tabla, como ya hacía `_ya_en_la_base`.
    """
    existente = _ExistenteCascada()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, codigo, nombre, tension_kv, ST_Y(geom), ST_X(geom) "
            "FROM red.subestacion WHERE distribuidora = %s ORDER BY id",
            (distribuidora,),
        )
        for id_, codigo, nombre, tension, lat, lon in cur.fetchall():
            existente.ids.add(id_)
            tension_f = float(tension) if tension is not None else None

            clave_cod = _clave_codigo(codigo, tension_f)
            if clave_cod is not None:
                existente.por_codigo.setdefault(clave_cod, []).append(id_)

            clave_pos = _clave_posicion(lat, lon, tension_f)
            if clave_pos is not None:
                existente.por_posicion.setdefault(clave_pos, []).append(id_)

            clave_nom = _clave_nombre_cascada(nombre, tension_f)
            existente.por_nombre.setdefault(clave_nom, []).append(id_)
    return existente


def _grupos_indistinguibles(
    subestaciones: list[Subestacion],
    capacidades: list[Capacidad] | None,
    cache: dict[str, "_ExistenteCascada"],
    del_lote: set[str],
) -> dict[str, str]:
    """Empareja grupos donde la ambigüedad da igual porque el valor es el mismo.

    En i-DE hay 860 posiciones con varias filas al mismo nivel de tensión. En 656 de
    ellas TODAS traen exactamente la misma capacidad disponible: emparejar en un orden
    o en otro da el mismo resultado, así que abstenerse solo serviría para perder unas
    1.400 subestaciones sin ganar exactitud.

    Se exige que se cumpla TODO: que el grupo entrante tenga más de uno, que todos
    traigan el mismo valor (y no nulo), y que el número de candidatos en la base
    coincida exactamente. Si algo no cuadra, no se decide aquí. En los 204 grupos donde
    los valores difieren de verdad (ST BENIDORM trae 18,93 / 23,21 / 22,25), esto no
    actúa y el caso queda como ambiguo, que es lo correcto.
    """
    valor_de = {c.entidad_id: c.disponible_mw for c in (capacidades or [])}

    grupos: dict[tuple[str, tuple], list[Subestacion]] = {}
    for sub in subestaciones:
        clave = _clave_posicion(sub.lat, sub.lon, sub.tension_kv)
        if clave is not None:
            grupos.setdefault((sub.distribuidora, clave), []).append(sub)

    asignacion: dict[str, str] = {}
    for (distribuidora, clave), grupo in grupos.items():
        if len(grupo) < 2:
            continue

        valores = {valor_de.get(s.id) for s in grupo}
        if len(valores) != 1 or None in valores:
            continue

        existente = cache.get(distribuidora)
        if existente is None:
            continue
        candidatos = [i for i in existente.por_posicion.get(clave, []) if i not in del_lote]
        if len(candidatos) != len(grupo):
            continue

        # Orden estable en ambos lados: como el valor es idéntico, el emparejamiento
        # concreto es irrelevante, pero el resultado debe ser reproducible.
        for entrante, id_existente in zip(
            sorted(grupo, key=lambda s: s.id), sorted(candidatos), strict=True
        ):
            asignacion[entrante.id] = id_existente

    return asignacion


def reconciliar_en_cascada(
    conn,
    subestaciones: list[Subestacion],
    capacidades: list[Capacidad] | None = None,
) -> Reconciliacion:
    """Empareja probando, en orden, id exacto → código → posición → nombre, y se queda
    con el primer escalón que dé un candidato único.

    Cada distribuidora identifica sus subestaciones de forma distinta y ninguna clave
    sirve para todas (por nombre, i-DE solo casaba 2 de 2.989; por posición, 1.937 de
    2.013). En vez de elegir una clave y perder lo que no cubre, se prueban todas y se
    confía en la primera que decida. Si un escalón ve más de un candidato, no decide y
    se pasa al siguiente: nunca se adivina.
    """
    resultado = Reconciliacion()
    equivalencias: dict[str, str] = {}
    cache: dict[str, _ExistenteCascada] = {}

    # Igual que en `reconciliar`: un id que el propio lote trae no puede ser además el
    # destino de otra fila del mismo lote.
    del_lote = {sub.id for sub in subestaciones}

    for sub in subestaciones:
        if sub.distribuidora not in cache:
            cache[sub.distribuidora] = _ya_en_la_base_cascada(conn, sub.distribuidora)

    por_grupo = _grupos_indistinguibles(subestaciones, capacidades, cache, del_lote)

    for sub in subestaciones:
        existente = cache[sub.distribuidora]

        if sub.id in existente.ids:
            resultado.emparejadas += 1
            resultado.por_metodo["id"] += 1
            resultado.subestaciones.append(sub)
            continue

        if sub.id in por_grupo:
            equivalencias[sub.id] = por_grupo[sub.id]
            sub.id = por_grupo[sub.id]
            resultado.emparejadas += 1
            resultado.por_metodo["grupo"] += 1
            resultado.subestaciones.append(sub)
            continue

        candidato_id: str | None = None
        metodo_ganador: str | None = None
        hubo_candidatos = False

        escalones = (
            ("codigo", existente.por_codigo, _clave_codigo(sub.codigo, sub.tension_kv)),
            ("posicion", existente.por_posicion, _clave_posicion(sub.lat, sub.lon, sub.tension_kv)),
            ("nombre", existente.por_nombre, _clave_nombre_cascada(sub.nombre, sub.tension_kv)),
        )
        for metodo, indice, clave in escalones:
            if clave is None:
                continue
            candidatos = [id_ for id_ in indice.get(clave, []) if id_ not in del_lote]
            if not candidatos:
                continue
            hubo_candidatos = True
            if len(candidatos) == 1:
                candidato_id = candidatos[0]
                metodo_ganador = metodo
                break
            # Más de un candidato: este escalón no decide, se prueba el siguiente.

        if candidato_id is not None:
            equivalencias[sub.id] = candidato_id
            sub.id = candidato_id
            resultado.emparejadas += 1
            resultado.por_metodo[metodo_ganador] += 1
        elif hubo_candidatos:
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
