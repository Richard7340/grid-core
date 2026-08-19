"""Indicadores de e·sios: lo que el sistema eléctrico paga, y DÓNDE lo paga.

El interés de esta fuente para un almacenamiento no está en el precio del mercado diario,
que es igual para toda la península y no ayuda a elegir emplazamiento. Está en las
restricciones técnicas: se pagan donde la red las necesita, son **locacionales**, y por eso
cruzarlas con los nudos es lo que puede convertir un mapa de capacidad en un mapa de
oportunidad. Por eso aquí la dimensión geográfica no es un campo más: viaja en la clave.

Sobre las condiciones de uso. REE las manda por correo al emitir el token:

    «no realice peticiones masivas, redundantes o innecesarias, tal como información ya
    descargada con anterioridad o información que se sabe que no se ha modificado, así
    como peticiones a indicadores inexistentes»

Esa condición no se cumple recordándola en un comentario. Se cumple porque para pedir algo
hay que pasar antes por `rango_pendiente()`, que mira lo ya descargado y devuelve `None`
si no hace falta pedir nada, y que se niega a hablar de un indicador que no está en el
catálogo. Saltárselo exige escribir código a propósito para saltárselo.

La otra condición —servir desde servidor propio y no desde los sistemas de REE— la cumple
la arquitectura del proyecto sin hacer nada especial: todo aterriza en PostGIS y el resto
del sistema lee de ahí.
"""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

CATALOGO = Path(__file__).resolve().parents[3] / "datos" / "esios" / "indicadores.json"


class IndicadorDesconocido(LookupError):
    """Ese indicador no está en el catálogo, y REE prohíbe preguntar por los que no existen."""


class SinToken(RuntimeError):
    """No hay token de e·sios configurado."""


@dataclass
class ResumenCatalogo:
    indicadores: int = 0


def catalogo_local() -> list:
    """El catálogo de indicadores tal como se descargó, desde disco.

    Se guarda una vez y se relee siempre. Volver a pedirlo a la API entraría de lleno en
    «información ya descargada con anterioridad».
    """
    if not CATALOGO.exists():
        raise FileNotFoundError(
            f"No está el catálogo en {CATALOGO}. Se descarga UNA vez con "
            f"`grid esios --catalogo`; no se pide en cada arranque."
        )
    return json.loads(CATALOGO.read_text(encoding="utf-8"))["indicators"]


def cargar_catalogo(conn) -> ResumenCatalogo:
    """Vuelca el catálogo a la base, para poder cruzarlo con el resto del sistema."""
    indicadores = catalogo_local()
    # De una en una son casi dos mil viajes a la base y unos siete segundos por llamada;
    # como esto se ejecuta en varios tests, la suite entera lo notaba.
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO mercado.indicador (id, nombre, descripcion)
            VALUES (%s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                nombre = excluded.nombre, descripcion = excluded.descripcion
            """,
            [(i["id"], i["name"], i.get("short_name")) for i in indicadores],
        )
    return ResumenCatalogo(indicadores=len(indicadores))


def indicadores_que_buscan(conn, texto: str) -> list:
    """Los indicadores cuyo nombre menciona eso.

    Existe para no tener que saberse 1.971 números de memoria, y para que quien configure
    el sistema pueda ver qué hay antes de pedir nada.
    """
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, nombre FROM mercado.indicador WHERE nombre ILIKE %s ORDER BY id",
            (f"%{texto}%",),
        )
        return [{"id": i, "nombre": n} for i, n in cur.fetchall()]


def _existe(conn, indicador: int) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM mercado.indicador WHERE id = %s", (indicador,))
        return cur.fetchone() is not None


def rango_pendiente(conn, indicador: int, desde: str, hasta: str):
    """Qué trozo de ese periodo falta de verdad, o `None` si no falta nada.

    Es el guardián de la condición de uso responsable. Antes de abrir ninguna conexión hay
    que pasar por aquí, y aquí se responde mirando lo que ya está descargado.

    La cobertura se calcula de forma deliberadamente conservadora: solo se recorta por el
    principio, avanzando mientras haya descargas que empalmen. Un hueco en medio hace que
    se vuelva a pedir desde ahí, que es preferible a dar por cubierto lo que no lo está:
    pedir de más incomoda a REE, pero dar por bueno un hueco falsea los datos.
    """
    if not _existe(conn, indicador):
        raise IndicadorDesconocido(
            f"El indicador {indicador} no está en el catálogo de e·sios. Las condiciones "
            f"del token prohíben expresamente pedir indicadores inexistentes."
        )

    inicio, fin = date.fromisoformat(desde), date.fromisoformat(hasta)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT desde, hasta FROM mercado.descarga_esios
            WHERE indicador = %s AND hasta >= %s AND desde <= %s
            ORDER BY desde
            """,
            (indicador, inicio, fin),
        )
        for d, h in cur.fetchall():
            if d <= inicio <= h + timedelta(days=1):
                inicio = max(inicio, h + timedelta(days=1))

    if inicio > fin:
        return None
    return (inicio.isoformat(), fin.isoformat())


def registrar_descarga(conn, indicador: int, desde: str, hasta: str, filas: int) -> None:
    """Deja constancia de lo pedido, para no volver a pedirlo y para saber de cuándo es."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO mercado.descarga_esios (indicador, desde, hasta, filas)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (indicador, desde, hasta) DO UPDATE SET
                pedido_en = now(), filas = excluded.filas
            """,
            (indicador, desde, hasta, filas),
        )


@dataclass
class ResumenDescarga:
    """Qué se pidió de verdad y por qué."""

    indicador: int = 0
    pedidas: int = 0
    guardadas: int = 0
    motivo: str = ""


def token() -> str:
    """El token de e·sios, del entorno o del `.env` local.

    Nunca se escribe en el repositorio ni se imprime: es personal del solicitante, y REE
    lo dice expresamente al emitirlo.
    """
    import os

    if os.environ.get("ESIOS_TOKEN"):
        return os.environ["ESIOS_TOKEN"]

    env = Path(__file__).resolve().parents[3] / ".env"
    if env.exists():
        for linea in env.read_text(encoding="utf-8").splitlines():
            if linea.startswith("ESIOS_TOKEN="):
                return linea.split("=", 1)[1].strip()

    raise SinToken(
        "No hay ESIOS_TOKEN. Se pide a consultasios@ree.es y se guarda en .env, que NO "
        "va al repositorio. El token es personal: cada persona pide el suyo."
    )


def pedir_a_esios(indicador: int, desde: str, hasta: str) -> list:
    """La única función que habla con REE de verdad.

    Se pasa como parámetro a `descargar_serie` para que el resto se pueda probar entero
    sin tocar sus servidores, que es además lo que ellos piden.
    """
    import json as _json
    import urllib.parse
    import urllib.request

    parametros = urllib.parse.urlencode({
        "start_date": f"{desde}T00:00:00Z", "end_date": f"{hasta}T23:59:59Z",
    })
    peticion = urllib.request.Request(
        f"https://api.esios.ree.es/indicators/{indicador}?{parametros}",
        headers={"x-api-key": token(), "Accept": "application/json"},
    )
    with urllib.request.urlopen(peticion, timeout=120) as respuesta:
        return _json.load(respuesta)["indicator"]["values"]


def descargar_serie(conn, indicador: int, desde: str, hasta: str, pedir=None) -> ResumenDescarga:
    """Trae la serie que falte, y solo la que falte.

    El orden importa y no es negociable: primero se pregunta qué falta, y solo si falta
    algo se abre una conexión con REE. Así, cumplir la condición de uso responsable no
    depende de que quien llame se acuerde.
    """
    pendiente = rango_pendiente(conn, indicador, desde, hasta)
    if pendiente is None:
        return ResumenDescarga(
            indicador=indicador, pedidas=0,
            motivo=(
                f"No se pidió nada: el periodo {desde}..{hasta} ya está descargado. "
                f"Repetirlo sería una petición redundante de las que REE prohíbe."
            ),
        )

    inicio, fin = pendiente
    valores = (pedir or pedir_a_esios)(indicador, inicio, fin)
    guardadas = guardar_valores(conn, indicador, valores)
    registrar_descarga(conn, indicador, inicio, fin, filas=guardadas)

    return ResumenDescarga(
        indicador=indicador, pedidas=len(valores), guardadas=guardadas,
        motivo=f"Pedido {inicio}..{fin} (del {desde}..{hasta} solicitado).",
    )


def guardar_valores(conn, indicador: int, valores: list) -> int:
    """Guarda una serie conservando dónde ocurrió cada valor.

    El `geo_id` va en la clave primaria: un mismo indicador se publica por zonas y, sin él,
    dos zonas se pisarían. Perder eso convertiría un dato locacional en una media, que es
    justo lo contrario de para lo que sirve.
    """
    guardados = 0
    with conn.cursor() as cur:
        for v in valores:
            cur.execute(
                """
                INSERT INTO mercado.valor_indicador
                    (indicador, momento, geo_id, geo_nombre, valor)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (indicador, momento, geo_id) DO UPDATE SET
                    valor = excluded.valor, geo_nombre = excluded.geo_nombre
                """,
                (indicador, v["datetime"], v.get("geo_id") or 0,
                 v.get("geo_name"), v["value"]),
            )
            guardados += 1
    return guardados
