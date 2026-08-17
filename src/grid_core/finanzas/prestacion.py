"""La prestación por reserva de capacidad: un pago que sube cuanto más tardas.

Desde el 22 de marzo de 2026, la demanda y el almacenamiento ya no depositan aval: pagan
una cuota mensual mientras retienen capacidad sin usarla (art. 11 del RDL 7/2026, que
derogó el art. 23 bis del RD 1183/2020).

Lo que de verdad cambia el modelo financiero no es el importe inicial, sino que **crece
cada seis meses que pasan desde que se obtuvo el permiso**. Es un reloj que corre contra
el promotor, y está puesto a propósito: sustituye al aval como mecanismo anti-especulación,
y quien retiene capacidad sin construir paga cada vez más por retenerla.

Un proyecto que tarda tres años en arrancar no paga tres veces el primer importe. Paga
bastante más, porque por el camino el factor ha subido cinco veces.

Tres cosas verificadas que conviene tener presentes:

- **El factor NO tiene techo.** Comprobado por búsqueda de «máximo», «tope» y «límite» en
  el art. 11 y en la DT 1ª: ninguna aparición. A los cinco años se sextuplica en los cuatro
  segmentos. El único límite real es firmar el contrato de acceso o que caduque el permiso.
- **El reloj no se para durante la construcción.** No hay causa de suspensión por obra en
  curso, licencia pendiente ni recurso. El escalado castiga justo al proyecto que se
  retrasa por motivos ajenos a su voluntad.
- **El pago cesa al firmar el contrato de acceso de terceros a la red** (art. 11.1 in
  fine). NO con la autorización de explotación ni con el acta de puesta en servicio. Eso
  lo convierte en una decisión del promotor, no en un dato exógeno.

El **término de potencia** lo publica la CNMC y cambia cada año, así que es un dato de
entrada obligatorio: el módulo no lleva ningún número dentro.
"""

from dataclasses import dataclass

# Factores de partida y su incremento semestral, por segmento tarifario.
# Disposición transitoria primera del RDL 7/2026, de 20 de marzo.
FACTORES = {
    "6.1TD": {"inicial": 0.4, "incremento_semestral": 0.2},
    "6.2TD": {"inicial": 0.6, "incremento_semestral": 0.3},
    "6.3TD": {"inicial": 1.0, "incremento_semestral": 0.5},
    "6.4TD": {"inicial": 1.5, "incremento_semestral": 0.75},
}

MESES_EXENTOS = 3
MESES_POR_SEMESTRE = 6

AVISO = (
    "El factor sube cada seis meses desde la obtención del permiso y NO tiene techo: "
    "verificado por búsqueda en el art. 11 y en la DT 1ª. El reloj tampoco se para durante "
    "la construcción. El pago cesa al firmar el contrato de acceso de terceros a la red "
    "(art. 11.1). La cuota se minora contra peajes al 100% el primer año y al 80% desde el "
    "segundo, PERO con dos topes: se ajusta por la ratio entre potencia contratada y "
    "capacidad reservada, y no puede superar el coste por peaje de cada factura, así que la "
    "recuperación es un flujo a descontar, no un neteo. Si el permiso caduca se pierde "
    "entera."
)


@dataclass
class Prestacion:
    segmento: str
    factor: float
    cuota_mensual_eur: float
    exento: bool
    meses_desde_el_permiso: int
    norma: str = "RDL 7/2026, de 20 de marzo"
    articulo: str = "art. 11 y disposición transitoria primera"
    aviso: str = AVISO
    meses_pagados: int = 0
    total_acumulado_eur: float = 0.0


def factor_k(segmento: str, meses_desde_el_permiso: int) -> float:
    """El factor multiplicador, que sube un escalón por cada semestre cumplido."""
    if segmento not in FACTORES:
        raise KeyError(
            f"segmento tarifario desconocido: '{segmento}'. Los definidos en la DT 1ª son "
            f"{', '.join(FACTORES)}; no se adivina el de uno que no esté."
        )
    tabla = FACTORES[segmento]
    semestres = max(0, meses_desde_el_permiso) // MESES_POR_SEMESTRE
    return tabla["inicial"] + semestres * tabla["incremento_semestral"]


def _cuota(
    segmento: str, potencia_kw: float, meses: int, termino_potencia_eur_kw_ano: float
) -> float:
    """Lo que se paga un mes concreto. Cero durante la exención inicial."""
    if meses < MESES_EXENTOS:
        return 0.0
    return termino_potencia_eur_kw_ano * factor_k(segmento, meses) * potencia_kw / 12


def prestacion_mensual(
    segmento: str,
    potencia_kw: float,
    meses_desde_el_permiso: int,
    termino_potencia_eur_kw_ano: float,
    meses_hasta_la_actividad: int | None = None,
) -> Prestacion:
    """La cuota de este mes y, si se dice cuánto durará el desarrollo, el total acumulado.

    `termino_potencia_eur_kw_ano` es obligatorio a propósito: lo publica la CNMC y cambia
    cada año, así que llevarlo dentro del módulo garantizaría que un día quede desfasado
    sin que nadie se entere.
    """
    cuota = _cuota(segmento, potencia_kw, meses_desde_el_permiso,
                   termino_potencia_eur_kw_ano)

    acumulado = 0.0
    pagados = 0
    if meses_hasta_la_actividad is not None:
        for mes in range(meses_desde_el_permiso, meses_hasta_la_actividad):
            del_mes = _cuota(segmento, potencia_kw, mes, termino_potencia_eur_kw_ano)
            if del_mes > 0:
                pagados += 1
            acumulado += del_mes

    return Prestacion(
        segmento=segmento,
        factor=factor_k(segmento, meses_desde_el_permiso),
        cuota_mensual_eur=cuota,
        exento=meses_desde_el_permiso < MESES_EXENTOS,
        meses_desde_el_permiso=meses_desde_el_permiso,
        meses_pagados=pagados,
        total_acumulado_eur=acumulado,
    )


# ---------------------------------------------------------------------------
# De la tensión del punto de conexión al segmento tarifario
# ---------------------------------------------------------------------------
#
# Circular 3/2020 de la CNMC, art. 6.2. Los cortes son INCLUSIVOS HACIA ARRIBA, y ahí se
# equivoca quien los escribe de memoria: exactamente 30, 72,5 y 145 kV SUBEN de segmento.
# Y resulta que son los valores nominales más habituales de la red española (30, 45, 66,
# 132, 220, 400), así que el error caería justo donde más duele.
#
# Ojo también a de dónde se toma la tensión: la Circular habla de «suministros conectados
# en tensiones...», es decir la del PUNTO DE CONEXIÓN. Derivarla del nudo de REE en vez del
# punto frontera desvía el segmento en toda conexión con transformación intermedia.
TRAMOS = (
    (1.0, 30.0, "6.1TD"),
    (30.0, 72.5, "6.2TD"),
    (72.5, 145.0, "6.3TD"),
    (145.0, float("inf"), "6.4TD"),
)


def segmento_de_tension(tension_kv: float) -> str | None:
    """El segmento tarifario de un punto de conexión, o None si no le corresponde ninguno.

    Devuelve None por debajo o justo en 1 kV: eso es nivel NT0, y la DT 1ª del RDL 7/2026
    sólo asigna factor k a los segmentos 6.1TD a 6.4TD. Un punto de exactamente 1 kV queda
    sujeto a la prestación por el art. 11.1 pero sin factor con el que calcularla: es una
    laguna de la norma, no un descuido de este módulo.
    """
    for minimo, maximo, segmento in TRAMOS:
        if minimo < tension_kv < maximo or (tension_kv == minimo and minimo > 1.0):
            return segmento
    return None


# ---------------------------------------------------------------------------
# Quién paga y quién no
# ---------------------------------------------------------------------------

TENSION_TRANSPORTE_KV = 220.0

AVISO_EXENCION = (
    "Ninguna norma dice con todas las letras «el almacenamiento no paga la prestación»: la "
    "conclusión se construye por interpretación sistemática y a contrario de cuatro normas "
    "(art. 6.1 de la Ley 24/2013 separa consumidores de titulares de almacenamiento; el "
    "art. 2.2.d) de la Circular 3/2020 exime de peajes a las baterías, de modo que la "
    "fórmula del art. 11.2 se queda sin segmento tarifario; y el resuelve quinto de la "
    "Resolución de la CNMC de 31/07/2026 solo amenaza con la prestación a quien NO se "
    "adapte). Es sólida, pero si el importe es material conviene confirmarla por escrito "
    "con el gestor de red."
)


@dataclass
class Sujecion:
    """Si un proyecto queda sujeto a la prestación, y por qué."""

    paga: bool
    motivo: str
    norma: str = "Resolución de la CNMC de 31/07/2026 (BOE-A-2026-17571)"
    definitivo: bool = False
    aviso: str = ""


def paga_prestacion(
    tecnologia: str,
    tension_kv: float,
    permiso_anterior_a_septiembre_2026: bool = False,
    convertido_a_flexible: bool = True,
) -> Sujecion:
    """¿Este proyecto paga la prestación por reserva de capacidad?

    Para el almacenamiento la respuesta es casi siempre que no, y con una única hipótesis
    de pago: un BESS en distribución con permiso de demanda anterior a septiembre de 2026
    que deje pasar la ventana de conversión de 2027. Es un riesgo de gestión con fecha
    límite, no un coste esperado.
    """
    if tecnologia not in ("BESS", "BESS_HIB"):
        return Sujecion(
            paga=True,
            motivo="Demanda ordinaria: sujeta por el art. 11.1 del RDL 7/2026 al estar el "
            "punto de conexión en 1 kV o más.",
            norma="RDL 7/2026, art. 11.1",
        )

    if tension_kv >= TENSION_TRANSPORTE_KV:
        return Sujecion(
            paga=False,
            motivo="Almacenamiento conectado a la red de TRANSPORTE: sus permisos «se "
            "consideran permisos de acceso flexible sin necesidad de reconversión» "
            "(resuelve quinto.5). Sin condición ni ventana temporal.",
            definitivo=True,
            aviso=AVISO_EXENCION,
        )

    if not permiso_anterior_a_septiembre_2026:
        return Sujecion(
            paga=False,
            motivo="Almacenamiento nuevo: sus solicitudes de acceso de demanda «se "
            "analizarán como solicitudes de acceso flexible» (resuelve primero.3). Nace "
            "flexible, no hay nada que convertir.",
            aviso=AVISO_EXENCION,
        )

    if convertido_a_flexible:
        return Sujecion(
            paga=False,
            motivo="Permiso convertido a acceso flexible dentro de la ventana: conserva "
            "las exenciones de peajes y cargos y queda fuera de la prestación.",
            aviso=AVISO_EXENCION,
        )

    return Sujecion(
        paga=True,
        motivo="ÚNICA hipótesis de pago: almacenamiento en distribución con permiso de "
        "demanda anterior a septiembre de 2026 que NO convierta sus permisos dentro de la "
        "ventana (aproximadamente de marzo a junio de 2027). Perderla implica perder "
        "también las exenciones de peajes y cargos (resuelve quinto.1.a).ii). Modélese "
        "como riesgo de gestión con fecha límite, no como coste esperado.",
    )
