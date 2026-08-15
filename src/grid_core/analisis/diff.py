"""El radar: qué ha cambiado en la red entre dos periodos.

Un archivo de datos que nadie mira no sirve de nada. Esto es lo que convierte el
histórico en un aviso: qué nudos han abierto capacidad, cuáles se han cerrado y cuáles
aparecen por primera vez.

El diff informa, no juzga: un nudo que abre capacidad pero está en concurso sale igual,
con su etiqueta, y decide quien lee.
"""

from dataclasses import dataclass

UMBRAL_POR_DEFECTO = 1.0  # MW. Por debajo de esto es ruido de redondeo, no una noticia.


@dataclass
class Cambio:
    tipo: str          # abre | cierra | nueva | desaparece
    red: str            # distribucion | transporte
    entidad_id: str
    nombre: str | None = None
    provincia: str | None = None
    ccaa: str | None = None
    tension_kv: float | None = None
    antes: float | None = None
    ahora: float | None = None
    variacion_mw: float | None = None
    estado_nudo: str | None = None
    viabilidad_fisica: str | None = None

    @property
    def es_noticia_buena(self) -> bool:
        return self.tipo in ("abre", "nueva")


SQL_FUENTES_SIN_COMPARACION = """
-- Distribuidoras que tienen dato en UNO de los dos periodos pero no en el otro: no se
-- pueden comparar, y forzarlo produce falsas alarmas en ambos sentidos. UFD no publicó
-- julio y su red entera salía como 139 altas; i-DE no tiene agosto porque su web está
-- caída y salían 327 desapariciones.
WITH presencia AS (
    SELECT s.distribuidora,
           count(*) FILTER (WHERE c.periodo = %(anterior)s) AS en_anterior,
           count(*) FILTER (WHERE c.periodo = %(nuevo)s)    AS en_nuevo
    FROM red.subestacion s
    JOIN red.capacidad c ON c.entidad_id = s.id AND c.entidad_tipo = 'rdd'
                        AND c.servicio = %(servicio)s
                        AND c.periodo IN (%(anterior)s, %(nuevo)s)
    GROUP BY s.distribuidora
)
SELECT distribuidora FROM presencia WHERE en_anterior = 0 OR en_nuevo = 0
"""


def fuentes_sin_comparacion(
    conn, anterior: str, nuevo: str, servicio: str = "gen"
) -> set[str]:
    """Distribuidoras a las que les falta el dato en alguno de los dos periodos.

    Sus entidades no se pueden clasificar ni como altas ni como bajas: no es que hayan
    aparecido o desaparecido, es que no hay con qué compararlas. Pasó en los dos
    sentidos: UFD no publicó julio y su red salía como 139 altas; i-DE no tiene agosto
    porque su web lleva doce días caída y salían 327 desapariciones.
    """
    with conn.cursor() as cur:
        cur.execute(SQL_FUENTES_SIN_COMPARACION,
                    {"anterior": anterior, "nuevo": nuevo, "servicio": servicio})
        return {fila[0] for fila in cur.fetchall()}


CONSULTA_DISTRIBUCION = """
SELECT s.id, s.nombre, s.provincia, s.ccaa, s.tension_kv,
       antes.disponible_mw, ahora.disponible_mw,
       ahora.estado_nudo, ahora.viabilidad_fisica, s.distribuidora
FROM red.subestacion s
LEFT JOIN red.capacidad antes
       ON antes.entidad_id = s.id AND antes.entidad_tipo = 'rdd'
      AND antes.periodo = %(anterior)s AND antes.servicio = %(servicio)s
LEFT JOIN red.capacidad ahora
       ON ahora.entidad_id = s.id AND ahora.entidad_tipo = 'rdd'
      AND ahora.periodo = %(nuevo)s AND ahora.servicio = %(servicio)s
WHERE antes.entidad_id IS NOT NULL OR ahora.entidad_id IS NOT NULL
"""

CONSULTA_TRANSPORTE = """
SELECT n.id, n.nombre, n.ccaa, n.tension_kv,
       antes.efectiva_mpe_mw, ahora.efectiva_mpe_mw
FROM red.nudo_rdt n
LEFT JOIN red.v_capacidad_efectiva_rdt antes
       ON antes.nudo_id = n.id AND antes.periodo = %(anterior)s
      AND antes.servicio = %(servicio)s
LEFT JOIN red.v_capacidad_efectiva_rdt ahora
       ON ahora.nudo_id = n.id AND ahora.periodo = %(nuevo)s
      AND ahora.servicio = %(servicio)s
WHERE antes.nudo_id IS NOT NULL OR ahora.nudo_id IS NOT NULL
"""


def _clasificar(antes, ahora, umbral: float) -> tuple[str, float] | None:
    """Devuelve (tipo, variación) o None si el cambio no merece contarse."""
    if antes is None and ahora is not None:
        return ("nueva", float(ahora)) if float(ahora) >= umbral else None
    if antes is not None and ahora is None:
        return ("desaparece", -float(antes)) if float(antes) >= umbral else None
    if antes is None or ahora is None:
        return None

    variacion = float(ahora) - float(antes)
    if abs(variacion) < umbral:
        return None
    return ("abre" if variacion > 0 else "cierra", variacion)


def comparar_distribucion(
    conn, anterior: str, nuevo: str, servicio: str = "gen",
    umbral_mw: float = UMBRAL_POR_DEFECTO,
) -> list[Cambio]:
    """Cambios en la red de distribución entre dos periodos."""
    sin_referencia = fuentes_sin_comparacion(conn, anterior, nuevo, servicio)

    with conn.cursor() as cur:
        cur.execute(CONSULTA_DISTRIBUCION,
                    {"anterior": anterior, "nuevo": nuevo, "servicio": servicio})
        filas = cur.fetchall()

    cambios = []
    for (id_, nombre, provincia, ccaa, tension, antes, ahora,
         estado, viabilidad, distribuidora) in filas:
        # Si su distribuidora no publicó el periodo anterior, no hay comparación posible.
        if distribuidora in sin_referencia:
            continue

        clasificado = _clasificar(antes, ahora, umbral_mw)
        if clasificado is None:
            continue
        tipo, variacion = clasificado
        cambios.append(Cambio(
            tipo=tipo, red="distribucion", entidad_id=id_, nombre=nombre,
            provincia=provincia, ccaa=ccaa,
            tension_kv=float(tension) if tension is not None else None,
            antes=float(antes) if antes is not None else None,
            ahora=float(ahora) if ahora is not None else None,
            variacion_mw=variacion, estado_nudo=estado, viabilidad_fisica=viabilidad,
        ))

    return sorted(cambios, key=lambda c: -abs(c.variacion_mw or 0))


def comparar_transporte(
    conn, anterior: str, nuevo: str, servicio: str = "generacion",
    umbral_mw: float = UMBRAL_POR_DEFECTO,
) -> list[Cambio]:
    """Cambios en la red de transporte, sobre la capacidad EFECTIVA.

    Se compara el margen para MPE, que es lo que vale para una fotovoltaica o un parque
    eólico normal, y ya descontado el límite de la zona compartida.
    """
    with conn.cursor() as cur:
        cur.execute(CONSULTA_TRANSPORTE,
                    {"anterior": anterior, "nuevo": nuevo, "servicio": servicio})
        filas = cur.fetchall()

    cambios = []
    for (id_, nombre, ccaa, tension, antes, ahora) in filas:
        clasificado = _clasificar(antes, ahora, umbral_mw)
        if clasificado is None:
            continue
        tipo, variacion = clasificado
        cambios.append(Cambio(
            tipo=tipo, red="transporte", entidad_id=id_, nombre=nombre, ccaa=ccaa,
            tension_kv=float(tension) if tension is not None else None,
            antes=float(antes) if antes is not None else None,
            ahora=float(ahora) if ahora is not None else None,
            variacion_mw=variacion,
        ))

    return sorted(cambios, key=lambda c: -abs(c.variacion_mw or 0))
