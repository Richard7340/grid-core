"""Llevar la geolocalización de los nudos de una instalación a la otra sin degradar nada.

La torre tiene los 950 nudos de transporte y ninguno situado. El Mac los tiene con punto,
tensión y procedencia de la coordenada, reconstruidas una a una. Lo que viaja aquí es eso:
dónde está el nudo y de dónde se sabe. Ni la capacidad de esos nudos, que manda en la
torre, ni las subestaciones, que la torre tiene en mayor número y de un master más nuevo.

La regla que gobierna el módulo entero es que el destino NUNCA pierde:

- Si al destino le falta el dato y el origen lo tiene, se rellena.
- Si los dos lo tienen, solo se sustituye cuando se puede DEMOSTRAR que el del origen es
  mejor, y con un criterio explícito, no con una corazonada.
- Un NULL del origen no es información: jamás pisa un dato del destino.
- En la duda, no se toca.
"""

from dataclasses import dataclass, field

from grid_core.ingesta.registro import anotar_carga

# El punto y su explicación son un paquete indivisible. `coord_origen` dice si la
# coordenada sale de OpenStreetMap o del centro de masas de las subestaciones que cuelgan
# del nudo, y `coord_muestras` de cuántas. Mover el punto sin ellas dejaría una coordenada
# que dice venir de otro sitio, que es peor que no tenerla: parece contrastable y no lo es.
# El repositorio ya trata las tres juntas en `SQL_NUDO`; aquí se respeta ese mismo trato.
GEOLOCALIZACION = ("geom", "coord_origen", "coord_muestras")

# Columnas que viajan solas y solo para rellenar un hueco. `tension_kv` va aquí porque la
# tensión del nudo se recuperó leyéndola de su NOMBRE (de 13 nudos con tensión a 950) y
# decide en qué categoría de código de red cae un proyecto: es dato de decisión.
# `carga_id` es de dónde salió la fila, y se trata igual que todo lo demás: se rellena si
# está vacío y no se pisa nunca.
COLUMNAS_SUELTAS = ("tension_kv", "carga_id")

COLUMNAS_LEIDAS = ("id",) + GEOLOCALIZACION + COLUMNAS_SUELTAS


@dataclass(frozen=True)
class CambioDeNudo:
    """Lo que se le haría a un nudo del destino, y por qué."""

    nudo_id: str
    motivo: str
    # columna -> (lo que trae el origen, lo que tiene ahora el destino)
    columnas: dict[str, tuple]


@dataclass
class PlanDeNudos:
    """Lo que se cambiaría, sin haberlo cambiado todavía."""

    cambios: list[CambioDeNudo] = field(default_factory=list)
    # Nudos que el origen tiene y el destino no. NO se insertan: esta función mejora nudos,
    # no los crea, y uno nuevo abriría sitio a capacidad y subestaciones que aquí no se han
    # mirado. Quedan nombrados para decidirlo aparte.
    solo_en_origen: list[str] = field(default_factory=list)
    # Las cargas del origen a las que apuntarían las filas tocadas, para poder replicarlas.
    cargas: dict[int, dict] = field(default_factory=dict)

    def resumen(self) -> dict:
        """Lo que se mira antes de dar el sí."""
        motivos: dict[str, int] = {}
        for cambio in self.cambios:
            motivos[cambio.motivo] = motivos.get(cambio.motivo, 0) + 1
        return {
            "nudos": len(self.cambios),
            "solo_en_origen": len(self.solo_en_origen),
            "cargas": len(self.cargas),
            "motivos": motivos,
        }


def _leer_nudos(conn) -> dict[str, dict]:
    with conn.cursor() as cur:
        cur.execute(f"SELECT {', '.join(COLUMNAS_LEIDAS)} FROM red.nudo_rdt")
        return {fila[0]: dict(zip(COLUMNAS_LEIDAS, fila)) for fila in cur.fetchall()}


def _nudos_del_destino(destino) -> set[str]:
    with destino.cursor() as cur:
        cur.execute("SELECT id FROM red.nudo_rdt")
        return {fila[0] for fila in cur.fetchall()}


def _mejora_la_coordenada(nudo: dict, actual: dict) -> str | None:
    """Si el punto del origen mejora al del destino, dice por qué. Si no, no dice nada.

    El único criterio para SUSTITUIR una coordenada que ya está es `coord_muestras`. Las
    coordenadas de los nudos de REE son todas reconstruidas, y una que sale de una
    subestación concreta (1 muestra) es un sitio real, mientras que el centro de masas de
    88 no está en ningún sitio y no sirve para dibujar un anillo de prospección.

    Cuando falta el contador de alguno de los dos lados no se sabe cuál es mejor, y no
    saberlo NO es lo mismo que saber que el del destino es peor. En la duda no se toca.
    """
    if nudo["geom"] is None:
        # Sin punto no hay mejora que valga, aunque el contador del origen sea menor:
        # copiar ese NULL borraría en silencio el trabajo de geolocalizar.
        return None
    if actual["geom"] is None:
        return "el destino no lo tenia situado"

    if nudo["coord_muestras"] is None or actual["coord_muestras"] is None:
        return None
    if nudo["coord_muestras"] < actual["coord_muestras"]:
        return "coordenada de menos muestras que la del destino"
    return None


def planear_fusion_de_nudos(origen, destino) -> PlanDeNudos:
    """Qué nudos del destino mejorarían con lo que sabe el origen. No escribe nada."""
    del_destino = _leer_nudos(destino)

    cambios: list[CambioDeNudo] = []
    solo_en_origen: list[str] = []
    for id_nudo, nudo in sorted(_leer_nudos(origen).items()):
        actual = del_destino.get(id_nudo)
        if actual is None:
            solo_en_origen.append(id_nudo)
            continue

        columnas: dict[str, tuple] = {}
        motivos: list[str] = []

        motivo = _mejora_la_coordenada(nudo, actual)
        if motivo:
            columnas.update({c: (nudo[c], actual[c]) for c in GEOLOCALIZACION})
            motivos.append(motivo)

        for columna in COLUMNAS_SUELTAS:
            if nudo[columna] is not None and actual[columna] is None:
                columnas[columna] = (nudo[columna], actual[columna])
                motivos.append(f"{columna} vacia en el destino")

        if columnas:
            cambios.append(CambioDeNudo(
                nudo_id=id_nudo, motivo="; ".join(motivos), columnas=columnas
            ))

    return PlanDeNudos(
        cambios=cambios,
        solo_en_origen=solo_en_origen,
        cargas=_cargas_de(origen, cambios),
    )


COLUMNAS_CARGA = ("fuente", "periodo", "servicio", "fichero", "sha256",
                  "filas", "estado")


def _cargas_de(origen, cambios: list[CambioDeNudo]) -> dict[int, dict]:
    """Las cargas del origen a las que apuntarían los nudos tocados."""
    ids = sorted({c.columnas["carga_id"][0] for c in cambios if "carga_id" in c.columnas})
    if not ids:
        return {}

    with origen.cursor() as cur:
        cur.execute(
            f"SELECT id, {', '.join(COLUMNAS_CARGA)} FROM red.carga WHERE id = ANY(%s)",
            (ids,),
        )
        return {fila[0]: dict(zip(COLUMNAS_CARGA, fila[1:])) for fila in cur.fetchall()}


@dataclass
class ResultadoNudos:
    """Lo que de verdad se tocó."""

    nudos: int = 0


def _hueco(columna: str, prefijo: str = "") -> str:
    """El hueco del parámetro. `geom` necesita decir que es geometría: viaja como texto."""
    tipo = "::geometry" if columna == "geom" else ""
    return f"%({prefijo}{columna})s{tipo}"


def aplicar_fusion_de_nudos(destino, plan: PlanDeNudos) -> ResultadoNudos:
    """Escribe en el destino lo que el plan dice, y solo eso.

    Dos cosas que hace el UPDATE y que son la garantía entera:

    Nombra las columnas del cambio una a una, así que ninguna otra puede moverse por
    descuido: ni el nombre, ni la comunidad, ni la capacidad de esos nudos, ni nada de las
    subestaciones, que en esta fusión no se tocan en absoluto.

    Y exige en el WHERE que el destino siga como estaba cuando se miró. Entre planear y
    aplicar puede pasar cualquier cosa, y un plan guardado de ayer no puede convertirse en
    una orden de sobrescribir. Es el equivalente al ON CONFLICT DO NOTHING de la fusión de
    capacidad: si el terreno cambió, el cambio no entra y se ve en el recuento.
    """
    traduccion = _replicar_cargas(destino, plan.cargas)

    tocados = 0
    with destino.cursor() as cur:
        for cambio in plan.cambios:
            columnas = list(cambio.columnas)
            valores = {c: cambio.columnas[c][0] for c in columnas}
            valores.update({f"visto_{c}": cambio.columnas[c][1] for c in columnas})
            valores["id"] = cambio.nudo_id
            if "carga_id" in valores:
                valores["carga_id"] = traduccion.get(valores["carga_id"])

            asignaciones = ", ".join(f"{c} = {_hueco(c)}" for c in columnas)
            intacto = " AND ".join(
                f"{c} IS NOT DISTINCT FROM {_hueco(c, 'visto_')}" for c in columnas
            )
            cur.execute(
                f"UPDATE red.nudo_rdt SET {asignaciones} WHERE id = %(id)s AND {intacto}",
                valores,
            )
            tocados += cur.rowcount
    destino.commit()
    return ResultadoNudos(nudos=tocados)


def fundir_nudos(origen, destino, confirmado: bool = False):
    """Planea y, solo si se confirma, aplica. Devuelve `(plan, resultado)`.

    En seco por omisión: sin `confirmado` no se escribe nada y lo que vuelve es el plan
    para mirarlo. Un atajo que escribiera por defecto se comería la razón de que planear y
    aplicar sean dos funciones distintas.
    """
    plan = planear_fusion_de_nudos(origen, destino)
    if not confirmado:
        return plan, None
    return plan, aplicar_fusion_de_nudos(destino, plan)


def _replicar_cargas(destino, cargas: dict[int, dict]) -> dict[int, int]:
    """Trae al destino las cargas del origen y devuelve la traducción de identificadores.

    `anotar_carga` es idempotente por (fuente, periodo, servicio, sha256), así que una
    carga que el destino ya conozca se reutiliza en vez de duplicarse.
    """
    return {id_origen: anotar_carga(destino, **carga)
            for id_origen, carga in cargas.items()}


# --- El enlace subestación→nudo -----------------------------------------------------
# Es topología, no geolocalización: de qué nudo de transporte cuelga cada subestación, que
# es lo que decide de dónde se lee el margen de acceso. La torre tiene 7.605 subestaciones
# bien situadas (mejor que el Mac) y solo 634 enlazadas, frente a 4.894 del Mac. Así que
# viaja LA COLUMNA DEL ENLACE Y NADA MÁS: traerse de paso el nombre o la coordenada
# degradaría justo aquello en lo que el destino es mejor.


@dataclass(frozen=True)
class EnlaceEnConflicto:
    """La misma subestación colgando de nudos distintos en cada instalación."""

    subestacion_id: str
    nudo_origen: str
    nudo_destino: str


@dataclass
class PlanDeEnlaces:
    """Los enlaces que se rellenarían, sin haberlos rellenado todavía."""

    enlaces: list[dict] = field(default_factory=list)
    # Una de las dos copias está equivocada y esta función no puede saber cuál.
    conflictos: list[EnlaceEnConflicto] = field(default_factory=list)
    # El enlace apunta a un nudo que el destino no tiene. La clave ajena lo rechazaría.
    sin_nudo_en_destino: list[dict] = field(default_factory=list)
    # Subestaciones que solo tiene el origen. No se crean: la torre tiene 1.566 más y de un
    # master más nuevo, así que insertar aquí sería meter un registro viejo donde sobra.
    solo_en_origen: list[str] = field(default_factory=list)

    def resumen(self) -> dict:
        return {
            "enlaces": len(self.enlaces),
            "conflictos": len(self.conflictos),
            "sin_nudo_en_destino": len(self.sin_nudo_en_destino),
            "solo_en_origen": len(self.solo_en_origen),
        }


@dataclass
class ResultadoEnlaces:
    enlaces: int = 0


def _enlaces(conn) -> dict[str, str | None]:
    with conn.cursor() as cur:
        cur.execute("SELECT id, nudo_rdt_id FROM red.subestacion")
        return dict(cur.fetchall())


def planear_fusion_de_enlaces(origen, destino) -> PlanDeEnlaces:
    """Qué subestaciones del destino se podrían enlazar con lo que sabe el origen."""
    del_destino = _enlaces(destino)
    nudos_del_destino = _nudos_del_destino(destino)

    plan = PlanDeEnlaces()
    for id_sub, nudo in sorted(_enlaces(origen).items()):
        if id_sub not in del_destino:
            plan.solo_en_origen.append(id_sub)
            continue
        if nudo is None:
            continue  # un hueco del origen no borra el enlace del destino

        actual = del_destino[id_sub]
        if actual is not None:
            if actual != nudo:
                plan.conflictos.append(EnlaceEnConflicto(id_sub, nudo, actual))
            continue

        fila = {"subestacion_id": id_sub, "nudo_rdt_id": nudo}
        if nudo not in nudos_del_destino:
            plan.sin_nudo_en_destino.append(fila)
        else:
            plan.enlaces.append(fila)

    return plan


def aplicar_fusion_de_enlaces(destino, plan: PlanDeEnlaces) -> ResultadoEnlaces:
    """Rellena los enlaces vacíos del destino, y solo eso.

    El WHERE exige que el enlace siga vacío, así que un plan viejo no puede pisar lo que el
    destino haya averiguado entretanto. Y el UPDATE nombra una sola columna.
    """
    enlazadas = 0
    with destino.cursor() as cur:
        for fila in plan.enlaces:
            cur.execute(
                "UPDATE red.subestacion SET nudo_rdt_id = %(nudo_rdt_id)s "
                "WHERE id = %(subestacion_id)s AND nudo_rdt_id IS NULL",
                fila,
            )
            enlazadas += cur.rowcount
    destino.commit()
    return ResultadoEnlaces(enlaces=enlazadas)


def fundir_enlaces_subestacion(origen, destino, confirmado: bool = False):
    """Planea y, solo si se confirma, aplica. Devuelve `(plan, resultado)`."""
    plan = planear_fusion_de_enlaces(origen, destino)
    if not confirmado:
        return plan, None
    return plan, aplicar_fusion_de_enlaces(destino, plan)
