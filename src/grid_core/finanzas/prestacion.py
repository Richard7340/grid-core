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

Tres cosas que este módulo NO sabe y que dice en vez de suponer:

- **Si el incremento tiene techo.** El texto leído no lo dice. Proyectado a diez años, un
  factor que sube 0,75 cada semestre da cifras absurdas, así que probablemente exista un
  límite en algún sitio; pero "probablemente" no se mete en un modelo financiero.
- **Qué acto detiene el pago.** La norma dice "hasta el inicio de la actividad". Si eso es
  la autorización de explotación, el acta de puesta en servicio o el primer consumo real
  cambia meses de cuota.
- **El término de potencia** lo publica la CNMC y cambia cada año, así que es un dato de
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
    "El factor sube cada seis meses desde la obtención del permiso y en el texto leído NO "
    "consta ningún TECHO: proyectado a varios años da cifras que conviene contrastar antes "
    "de usarlas. Tampoco está resuelto qué acto marca el «inicio de la actividad» que "
    "detiene el pago. La cuota se minora contra peajes al 100% el primer año y al 80% "
    "desde el segundo, de modo que no se pierde entera: se adelanta."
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
