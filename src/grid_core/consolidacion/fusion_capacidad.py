"""Añadir a una instalación la capacidad que solo tiene la otra, sin tocar la suya.

grid-core está duplicado: la torre lleva la serie larga de capacidad y el Mac lleva otra
más corta, pero cada una tiene periodos que a la otra le faltan. Juntarlas no es volcar una
sobre otra. El histórico de capacidad es INMUTABLE por diseño (`_comprobar_colisiones` en
el repositorio lo defiende desde la ingesta), así que la única operación legítima aquí es
AÑADIR las claves que el destino no tiene y no tocar ni un valor de las que sí tiene.

Por eso el módulo tiene dos funciones y no una: `planear_fusion` mira y no escribe,
`aplicar_fusion` escribe solo lo que el plan dice. Se puede leer entero lo que va a pasar
antes de que pase, que es lo que se le pide a una operación sobre datos de doce meses.
"""

from dataclasses import dataclass, field

from grid_core.ingesta.registro import anotar_carga

# Las claves reales de cada tabla, no el periodo suelto. Dos distribuidoras publicando el
# mismo mes son entidades distintas y no se pisan; generación y demanda tampoco. Y desde
# que la posición forma parte de la clave primaria de `red.capacidad`, comparar sin ella
# daría por presente un mes que solo está a medias.
CLAVE_CAPACIDAD = ("entidad_id", "entidad_tipo", "periodo", "servicio", "posicion")
CLAVE_CAPACIDAD_RDT = ("nudo_id", "periodo", "servicio")


# `carga_id` NO entra en la comparación de valores. Es un `bigserial` de cada base: la
# misma carga tiene números distintos en la torre y en el Mac, así que compararlo daría un
# conflicto en cada fila y taparía los de verdad. La trazabilidad se conserva de otra
# manera, replicando la carga de origen en el destino.
COLUMNAS_LOCALES = ("carga_id",)


@dataclass(frozen=True)
class Conflicto:
    """Una clave que está en las dos instalaciones con valores que no coinciden.

    No se resuelve aquí a propósito. El histórico es inmutable: si dos copias discrepan
    sobre un mes ya cerrado, alguien tiene que mirar de qué fichero salió cada una.
    """

    tabla: str
    clave: tuple
    # columna -> (lo que dice el origen, lo que dice el destino)
    diferencias: dict[str, tuple]


@dataclass
class PlanDeFusion:
    """Lo que se añadiría, sin haberlo añadido todavía."""

    capacidad: list[dict] = field(default_factory=list)
    capacidad_rdt: list[dict] = field(default_factory=list)
    conflictos: list[Conflicto] = field(default_factory=list)
    # Capacidad de transporte cuyo nudo no existe en el destino. No se inserta (la clave
    # ajena la rechazaría) y no se calla: queda a la vista para migrar antes los nudos.
    sin_nudo_en_destino: list[dict] = field(default_factory=list)
    # Las cargas del origen a las que apuntan las filas que se añadirían, tal cual están
    # allí. Viajan con el plan porque sin ellas el destino no podría decir de qué fichero
    # salió cada fila nueva, y una fila sin procedencia no se puede contrastar con nada.
    cargas: dict[int, dict] = field(default_factory=dict)
    # Columnas que el origen tiene y el destino no. Su dato es lo único que la fusión no
    # puede traer, así que se nombran: es la señal de que las dos instalaciones no van con
    # el mismo esquema y de que hay que aplicarlo antes de fundir para no perderlas.
    columnas_solo_en_origen: list[str] = field(default_factory=list)

    def resumen(self) -> dict:
        """Lo que se mira antes de dar el sí. Nadie va a leer las filas una a una."""
        return {
            "capacidad": len(self.capacidad),
            "capacidad_rdt": len(self.capacidad_rdt),
            "conflictos": len(self.conflictos),
            "sin_nudo_en_destino": len(self.sin_nudo_en_destino),
            "cargas": len(self.cargas),
            "columnas_solo_en_origen": list(self.columnas_solo_en_origen),
            "periodos": sorted({f["periodo"] for f in self.capacidad}
                               | {f["periodo"] for f in self.capacidad_rdt}),
        }


@dataclass
class ResultadoFusion:
    """Lo que de verdad entró."""

    capacidad: int = 0
    capacidad_rdt: int = 0
    cargas: int = 0


class FusionConConflictos(RuntimeError):
    """El plan trae claves que las dos instalaciones cuentan distinto."""


def _columnas(conn, tabla: str) -> list[str]:
    """Las columnas que la tabla tiene EN ESTA base.

    Se preguntan en vez de escribirse a mano porque las dos instalaciones pueden ir con
    esquemas distintos: el fichero de esquema crece a base de `ALTER TABLE ADD COLUMN`.
    """
    esquema, nombre = tabla.split(".")
    with conn.cursor() as cur:
        cur.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = %s AND table_name = %s ORDER BY ordinal_position",
            (esquema, nombre),
        )
        return [fila[0] for fila in cur.fetchall()]


def _leer(conn, tabla: str, columnas: list[str]) -> list[dict]:
    lista = ", ".join(columnas)
    with conn.cursor() as cur:
        cur.execute(f"SELECT {lista} FROM {tabla}")
        return [dict(zip(columnas, fila)) for fila in cur.fetchall()]


def _clave(fila: dict, clave: tuple[str, ...]) -> tuple:
    return tuple(fila[c] for c in clave)


def _comparar(origen, destino, tabla: str, clave: tuple[str, ...]):
    """Separa lo que falta de lo que discrepa, a nivel de la clave real de la tabla.

    Se compara sobre las columnas que existen en LAS DOS bases. Las dos instalaciones
    pueden ir con esquemas distintos, y dar por diferente una fila porque a un lado le
    falta una columna sería confundir «esta base sabe menos» con «estos datos no cuadran».
    """
    del_destino = _columnas(destino, tabla)
    comunes = [c for c in _columnas(origen, tabla) if c in del_destino]
    solo_origen = [c for c in _columnas(origen, tabla) if c not in del_destino]
    valores = [c for c in comunes if c not in clave and c not in COLUMNAS_LOCALES]

    filas_destino = {
        _clave(f, clave): f for f in _leer(destino, tabla, comunes)
    }

    faltantes: list[dict] = []
    conflictos: list[Conflicto] = []
    for fila in _leer(origen, tabla, comunes):
        gemela = filas_destino.get(_clave(fila, clave))
        if gemela is None:
            faltantes.append(fila)
            continue

        diferencias = {c: (fila[c], gemela[c]) for c in valores if fila[c] != gemela[c]}
        if diferencias:
            conflictos.append(
                Conflicto(tabla=tabla, clave=_clave(fila, clave), diferencias=diferencias)
            )

    return faltantes, conflictos, solo_origen


def _nudos_del_destino(destino) -> set[str]:
    with destino.cursor() as cur:
        cur.execute("SELECT id FROM red.nudo_rdt")
        return {fila[0] for fila in cur.fetchall()}


COLUMNAS_CARGA = ("fuente", "periodo", "servicio", "fichero", "sha256",
                  "filas", "estado")


def _cargas_de(origen, filas: list[dict]) -> dict[int, dict]:
    """Las cargas del origen a las que apuntan estas filas, para poder replicarlas."""
    ids = sorted({f["carga_id"] for f in filas if f.get("carga_id") is not None})
    if not ids:
        return {}

    lista = ", ".join(COLUMNAS_CARGA)
    with origen.cursor() as cur:
        cur.execute(f"SELECT id, {lista} FROM red.carga WHERE id = ANY(%s)", (ids,))
        return {fila[0]: dict(zip(COLUMNAS_CARGA, fila[1:])) for fila in cur.fetchall()}


def planear_fusion(origen, destino) -> PlanDeFusion:
    """Qué hay en el origen que el destino no tenga. No escribe nada."""
    capacidad, conflictos, solo_origen = _comparar(
        origen, destino, "red.capacidad", CLAVE_CAPACIDAD
    )
    rdt, conflictos_rdt, solo_origen_rdt = _comparar(
        origen, destino, "red.capacidad_rdt", CLAVE_CAPACIDAD_RDT
    )

    conocidos = _nudos_del_destino(destino)
    sin_nudo = [f for f in rdt if f["nudo_id"] not in conocidos]

    con_nudo = [f for f in rdt if f["nudo_id"] in conocidos]

    return PlanDeFusion(
        capacidad=capacidad,
        capacidad_rdt=con_nudo,
        conflictos=conflictos + conflictos_rdt,
        sin_nudo_en_destino=sin_nudo,
        cargas=_cargas_de(origen, capacidad + con_nudo),
        columnas_solo_en_origen=solo_origen + solo_origen_rdt,
    )


def _replicar_cargas(destino, cargas: dict[int, dict]) -> dict[int, int]:
    """Trae al destino las cargas del origen y devuelve la traducción de identificadores.

    `anotar_carga` ya es idempotente por (fuente, periodo, servicio, sha256), así que una
    carga que el destino ya conozca no se duplica: se reutiliza la suya. La huella es la
    misma porque es la del fichero, no la de la base.
    """
    traduccion = {}
    for id_origen, carga in cargas.items():
        traduccion[id_origen] = anotar_carga(destino, **carga)
    return traduccion


def _insertar(destino, tabla: str, filas: list[dict], traduccion: dict[int, int]) -> int:
    """Inserta sin pisar nada. El ON CONFLICT DO NOTHING no es una comodidad: es la
    garantía de que esto NUNCA reescribe una fila del destino, ni siquiera aplicando un
    plan viejo o repitiendo una fusión que se quedó a medias."""
    if not filas:
        return 0

    columnas = list(filas[0])
    lista = ", ".join(columnas)
    huecos = ", ".join(f"%({c})s" for c in columnas)
    sql = f"INSERT INTO {tabla} ({lista}) VALUES ({huecos}) ON CONFLICT DO NOTHING"

    insertadas = 0
    with destino.cursor() as cur:
        for fila in filas:
            fila = dict(fila)
            fila["carga_id"] = traduccion.get(fila.get("carga_id"))
            cur.execute(sql, fila)
            insertadas += cur.rowcount
    destino.commit()
    return insertadas


def aplicar_fusion(destino, plan: PlanDeFusion,
                   aun_con_conflictos: bool = False) -> ResultadoFusion:
    """Escribe en el destino lo que el plan dice, y solo eso.

    Con conflictos se planta. Que dos copias discrepen sobre un mes ya cerrado no se
    despacha al vuelo: o se mira de dónde salió cada valor, o se dice a propósito que se
    ha visto y que se quiere seguir igual, en cuyo caso las filas en conflicto se quedan
    como están en el destino y solo entran las que faltaban.
    """
    if plan.conflictos and not aun_con_conflictos:
        raise FusionConConflictos(
            f"{len(plan.conflictos)} claves con valores distintos en las dos instalaciones. "
            "El histórico es inmutable: reviso de qué fichero salió cada una antes de "
            "fundir, o llamo con aun_con_conflictos=True para añadir solo lo que falta."
        )

    traduccion = _replicar_cargas(destino, plan.cargas)

    return ResultadoFusion(
        capacidad=_insertar(destino, "red.capacidad", plan.capacidad, traduccion),
        capacidad_rdt=_insertar(destino, "red.capacidad_rdt", plan.capacidad_rdt, traduccion),
        cargas=len(traduccion),
    )
