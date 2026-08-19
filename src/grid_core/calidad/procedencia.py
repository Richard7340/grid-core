"""De dónde viene cada dato del sistema y cuándo se actualizó por última vez.

Un motor que cruza red, normativa, códigos técnicos y capas territoriales solo vale lo que
valga el más viejo de sus datos. Si la capacidad de acceso es de este mes pero la normativa
se verificó hace dos años, el resultado sale con el mismo aspecto de solidez y no lo tiene.
Esa asimetría no se nota en ninguna pantalla salvo que alguien la enseñe a propósito.

Responde cuatro preguntas que hay que poder hacerle a la plataforma en cualquier momento:

- **Qué tengo.** Las fuentes que alimentan cada familia de criterios del motor.
- **De cuándo es.** La última actualización real, medida contra la base, no declarada.
- **Qué me falta.** Las fuentes registradas pero vacías, que son peores que las ausentes
  porque parece que están.
- **Cada cuánto debería llegar.** No es lo mismo la capacidad, que se publica cada mes,
  que la normativa, que verifica una persona leyendo boletines.

La distinción entre automático y manual importa más de lo que parece. Una fuente mensual
que lleva tres meses parada está rota. Una manual que lleva tres meses igual está
perfectamente bien, porque nadie ha cambiado la ley.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from grid_core.db import conectar

CONFIG = Path(__file__).resolve().parents[3] / "config"


@dataclass(frozen=True)
class Fuente:
    """Una fuente de datos del sistema y cómo comprobar su estado."""

    clave: str
    nombre: str
    familia: str
    # mensual: llega sola y si se para, está rota.
    # manual: la revisa una persona; llevar meses quieta puede ser correcto.
    cadencia: str
    proveedor: str
    tabla: str | None = None
    # Fichero de configuración con su propio `verificado_en`, para lo que no vive en la base.
    fichero: str | None = None


FUENTES: tuple = (
    Fuente("capacidad_rdt", "Capacidad de acceso en transporte", "red", "mensual",
           "Red Eléctrica de España", tabla="red.capacidad_rdt"),
    Fuente("capacidad_rdd", "Capacidad de acceso en distribución", "red", "mensual",
           "Las cinco distribuidoras", tabla="red.capacidad"),
    Fuente("subestaciones", "Maestro de subestaciones", "red", "mensual",
           "REE y distribuidoras", tabla="red.subestacion"),
    Fuente("normativa_autonomica", "Normativa de las 17 comunidades", "juridico", "manual",
           "Boletines oficiales, verificados uno a uno", tabla="tramitacion.norma"),
    Fuente("expropiacion", "Facultad de expropiar y umbrales", "juridico", "manual",
           "Ley 24/2013 y normativa autonómica", tabla="suelo.facultad_expropiar",
           fichero="expropiacion.json"),
    Fuente("autoconsumo", "Criterios de proximidad y regímenes", "juridico", "manual",
           "RD 244/2019 y sus modificaciones", tabla="autoconsumo.criterio_proximidad",
           fichero="autoconsumo.json"),
    Fuente("comunidades_energeticas", "Figuras y normativa autonómica", "juridico", "manual",
           "Directivas UE y Ley 24/2013", tabla="autoconsumo.figura_comunitaria",
           fichero="comunidades_energeticas.json"),
    Fuente("codigos_red", "Categorías y requisitos técnicos", "tecnico", "manual",
           "RD 647/2020 y Orden TED/749/2020", tabla="codigos_red.umbral",
           fichero="codigos_red.json"),
    Fuente("capas_territoriales", "Geometrías de restricción", "territorial", "manual",
           "116 servicios WMS/WFS oficiales", tabla="capas.geometria"),
    Fuente("edificios_catastro", "Edificios y cubiertas", "territorial", "manual",
           "Dirección General del Catastro (descarga ATOM por municipio)",
           tabla="catastro.edificio"),
    Fuente("suelo_disponible", "Suelo con oferta de precio", "territorial", "manual",
           "Portales y ofertas recogidas a mano", tabla="costes.suelo"),
    # Se publica en tiempo casi real, pero la ingesta la dispara una persona pidiendo un
    # periodo: por eso «manual». Marcarla mensual haría que el sistema la diera por rota
    # cada vez que nadie hubiera pedido nada, que es distinto de que la fuente falle.
    Fuente("esios_indicadores", "Indicadores del sistema eléctrico (restricciones, banda)",
           "mercado", "manual",
           "Red Eléctrica · API de e·sios (token personal)",
           tabla="mercado.valor_indicador"),
)


def _fecha_de_fichero(nombre: str) -> str | None:
    """El `verificado_en` que declara el propio catálogo, no la fecha del sistema.

    Se lee del contenido y no del `mtime` del fichero porque tocar el JSON para arreglar
    una coma no significa haber vuelto a comprobar la ley.
    """
    import json

    ruta = CONFIG / nombre
    if not ruta.exists():
        return None
    try:
        return json.loads(ruta.read_text(encoding="utf-8")).get("verificado_en")
    except (ValueError, OSError):
        return None


def _fecha_de_normativa() -> str | None:
    """La verificación MÁS ANTIGUA de las 17 fichas autonómicas.

    Se coge la más vieja y no la más nueva a propósito: el conjunto vale lo que valga su
    comunidad peor revisada. Presumir de la fecha más reciente sería maquillar.
    """
    import json

    carpeta = CONFIG / "normativa"
    if not carpeta.is_dir():
        return None
    fechas = []
    for ruta in carpeta.glob("*.json"):
        try:
            fecha = json.loads(ruta.read_text(encoding="utf-8")).get("verificado_en")
        except (ValueError, OSError):
            continue
        if fecha:
            fechas.append(fecha)
    return min(fechas) if fechas else None


def _fecha_de_capas(cur) -> str | None:
    """La verificación más antigua de los servicios de capas, por la misma razón."""
    try:
        cur.execute("SELECT min(verificado_en) FROM capas.servicio WHERE verificado_en IS NOT NULL")
        fecha = cur.fetchone()[0]
    except Exception:
        return None
    if fecha is None:
        return None
    return fecha.isoformat() if hasattr(fecha, "isoformat") else str(fecha)


def _ultima_carga(cur, tabla: str) -> str | None:
    """Cuándo se cargó por última vez algo de esta tabla, si hay registro de cargas."""
    if not tabla.startswith("red."):
        return None
    cur.execute("SELECT max(cargado_en) FROM red.carga")
    fecha = cur.fetchone()[0]
    return fecha.date().isoformat() if fecha else None


def estado_de_los_datos(conn=None) -> list:
    """Qué hay, de dónde viene, de cuándo es y cuánto tiene.

    Las fuentes que no se pueden consultar no desaparecen del listado: se devuelven con
    `filas=0` y estado «vacía», porque una fuente registrada y sin datos es peor que una
    ausente. La ausente se nota; la vacía parece que está.
    """
    propia = conn is None
    conexion = conectar() if propia else None
    conn = conexion.__enter__() if propia else conn
    salida = []
    try:
        with conn.cursor() as cur:
            for f in FUENTES:
                filas = 0
                if f.tabla:
                    try:
                        cur.execute(f"SELECT count(*) FROM {f.tabla}")
                        filas = cur.fetchone()[0]
                    except Exception:
                        # Una tabla que aún no existe es un dato pendiente, no un error
                        # del módulo: se reporta con cero y se sigue.
                        conn.rollback()
                        filas = 0

                if f.clave == "normativa_autonomica":
                    actualizado = _fecha_de_normativa()
                elif f.clave == "capas_territoriales":
                    actualizado = _fecha_de_capas(cur)
                elif f.fichero:
                    actualizado = _fecha_de_fichero(f.fichero)
                else:
                    actualizado = _ultima_carga(cur, f.tabla or "")
                salida.append({
                    "clave": f.clave,
                    "nombre": f.nombre,
                    "familia": f.familia,
                    "cadencia": f.cadencia,
                    "proveedor": f.proveedor,
                    "tabla": f.tabla,
                    "filas": filas,
                    "actualizado_en": actualizado,
                    "estado": "vacía" if filas == 0 else "cargada",
                })
    finally:
        if propia:
            conexion.__exit__(None, None, None)
    return salida


def fuentes_desactualizadas(dias: int = 90, conn=None) -> list:
    """Las que llevan más de ese tiempo sin tocarse.

    Sin fecha conocida NO se cuenta como desactualizada: no saber cuándo se actualizó algo
    es otro problema distinto, y mezclarlos haría que este aviso perdiera fuerza.
    """
    limite = datetime.now(timezone.utc).date() - timedelta(days=dias)
    viejas = []
    for e in estado_de_los_datos(conn):
        if not e["actualizado_en"]:
            continue
        try:
            fecha = datetime.fromisoformat(e["actualizado_en"]).date()
        except ValueError:
            continue
        if fecha < limite:
            viejas.append(e["clave"])
    return viejas


def sin_fecha_conocida(conn=None) -> list:
    """Fuentes cargadas de las que no se sabe cuándo se actualizaron.

    Se separa a propósito de las desactualizadas: son dos problemas distintos y el segundo
    es más incómodo, porque no se puede ni medir.
    """
    return [
        e["clave"] for e in estado_de_los_datos(conn)
        if e["filas"] > 0 and not e["actualizado_en"]
    ]


def resumen_de_frescura(conn=None) -> dict:
    """El estado de los datos de un vistazo, para la cabecera del panel."""
    estado = estado_de_los_datos(conn)
    return {
        "fuentes": len(estado),
        "cargadas": sum(1 for e in estado if e["filas"] > 0),
        "vacias": sum(1 for e in estado if e["filas"] == 0),
        "sin_fecha": len([e for e in estado if e["filas"] > 0 and not e["actualizado_en"]]),
        "filas_totales": sum(e["filas"] for e in estado),
    }


# Tablas cuyas filas apuntan a la carga que las trajo. La trazabilidad de fila es lo que
# permite volver al fichero original y comparar número a número contra lo que publicó el
# proveedor. Sin ella solo se sabe que la tabla se tocó, no de dónde salió cada dato.
TABLAS_CON_CARGA = (
    "red.capacidad", "red.capacidad_rdt", "red.zona_rdt", "red.margen_criterio_rdt",
    "red.subestacion", "red.nudo_rdt",
)


def filas_sin_procedencia(conn=None) -> list:
    """Cuántas filas de cada tabla no saben de qué carga vienen.

    Una fila sin carga no se puede auditar: no hay fichero, ni sha256, ni fecha contra
    la que contrastarla. Y desde fuera se ve exactamente igual que una trazada, que es
    lo que la hace peligrosa.
    """
    propia = conn is None
    conexion = conectar() if propia else None
    conn = conexion.__enter__() if propia else conn
    try:
        huecos = []
        with conn.cursor() as cur:
            for tabla in TABLAS_CON_CARGA:
                cur.execute(
                    f"SELECT count(*), count(*) FILTER (WHERE carga_id IS NULL) FROM {tabla}"
                )
                total, sin_carga = cur.fetchone()
                huecos.append({
                    "tabla": tabla,
                    "total": total,
                    "sin_carga": sin_carga,
                    "trazadas_pct": round(100.0 * (total - sin_carga) / total, 1) if total else None,
                })
        return huecos
    finally:
        if propia:
            conexion.__exit__(None, None, None)


def enlazar_cargas_huerfanas(conn=None) -> dict:
    """Devuelve a cada fila sin trazar la carga que la trajo, cuando se puede saber.

    La regla es estricta a propósito: solo se enlaza si para ese periodo hay **una sola**
    carga buena. Con dos, la fila pudo venir de cualquiera de las dos y elegir sería
    inventarse la procedencia, que es peor que no tenerla: un origen falso no se
    distingue de uno verdadero, y el hueco sí se ve.

    Solo escribe `carga_id`. No toca ningún valor de capacidad: el histórico sigue
    siendo inmutable.
    """
    propia = conn is None
    conexion = conectar() if propia else None
    conn = conexion.__enter__() if propia else conn
    try:
        enlazadas = {}
        with conn.cursor() as cur:
            # Todo lo que sale del mismo Excel de REE comparte carga: la capacidad del
            # nudo, su zona de capacidad compartida y sus márgenes por criterio.
            for tabla in ("red.capacidad_rdt", "red.zona_rdt", "red.margen_criterio_rdt"):
                cur.execute(
                    f"""
                    WITH unica AS (
                        SELECT periodo, min(id) AS carga_id
                        FROM red.carga
                        WHERE servicio = 'rdt' AND estado = 'ok'
                        GROUP BY periodo HAVING count(*) = 1
                    )
                    UPDATE {tabla} t SET carga_id = u.carga_id
                    FROM unica u
                    WHERE t.periodo = u.periodo AND t.carga_id IS NULL
                    """
                )
                enlazadas[tabla] = cur.rowcount

            # En distribución la carga es por distribuidora y servicio, no solo por
            # periodo: cada una publica su propio fichero. La fuente se alcanza desde la
            # subestación a la que pertenece la fila.
            cur.execute(
                """
                WITH unica AS (
                    SELECT fuente, periodo, servicio, min(id) AS carga_id
                    FROM red.carga
                    WHERE servicio IN ('gen', 'dem') AND estado = 'ok'
                    GROUP BY fuente, periodo, servicio HAVING count(*) = 1
                )
                UPDATE red.capacidad c SET carga_id = u.carga_id
                FROM red.subestacion s, unica u
                WHERE c.entidad_id = s.id AND c.entidad_tipo = 'rdd'
                  AND s.distribuidora = u.fuente
                  AND c.periodo = u.periodo AND c.servicio = u.servicio
                  AND c.carga_id IS NULL
                """
            )
            enlazadas["red.capacidad"] = cur.rowcount
        conn.commit()
        return enlazadas
    finally:
        if propia:
            conexion.__exit__(None, None, None)
