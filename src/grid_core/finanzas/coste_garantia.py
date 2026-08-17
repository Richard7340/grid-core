"""Lo que cuesta PORTAR una garantía, según la forma en que se constituya.

La ley dice cuánto hay que garantizar (40 €/kW) pero no lo que cuesta hacerlo: las
comisiones son libres por mandato del art. 3.1 de la Orden EHA/2899/2011. Ese número solo
sale de cotizaciones reales, y sin él no se puede comparar poner el dinero con contratar
una póliza.

**El riesgo de este módulo es meter una cifra de oídas.** Una comisión del 1,5% anual y
una del 1,5% trimestral se escriben casi igual y se diferencian en cuatro veces: sobre una
garantía de dos millones son 30.000 € o 120.000 €. Por eso la periodicidad es un argumento
obligatorio y sin valor por defecto, y toda cifra sin procedencia se marca como no
verificada.

Y una asimetría que conviene no perder de vista: la forma cambia lo que cuesta LLEVAR la
garantía, no lo que se pierde si te la ejecutan. Ejecutada, el garante repercute los
40 €/kW enteros (art. 23.6 del RD 1183/2020). La póliza abarata portarla, no perderla.
"""

from dataclasses import dataclass

VECES_AL_ANO = {"anual": 1, "semestral": 2, "trimestral": 4, "mensual": 12}

AVISO_SIN_VERIFICAR = (
    "Tasa sin procedencia declarada. No hay precio regulado: las comisiones son libres "
    "(art. 3.1 de la Orden EHA/2899/2011), así que este número solo vale si sale de una "
    "cotización real. Pídanse dos o tres, y ojo con la periodicidad: una tasa trimestral "
    "cuesta cuatro veces una anual escrita igual."
)

PERDIDA_INTEGRA = (
    "La ejecución de la garantía repercute el importe ÍNTEGRO al promotor, sea cual sea la "
    "forma en que se constituyó (art. 23.6 del RD 1183/2020). La póliza abarata portarla, "
    "no perderla."
)


@dataclass
class CosteDeGarantia:
    importe_eur: float
    tasa: float
    periodicidad: str
    anos: int
    coste_anual_eur: float
    coste_total_eur: float
    perdida_si_se_ejecuta_eur: float
    verificado: bool
    procedencia: str = ""
    coste_de_inmovilizar_eur: float | None = None
    forma_mas_barata: str | None = None
    aviso: str = ""
    riesgo: str = PERDIDA_INTEGRA


def coste_de_portar(
    importe_eur: float,
    tasa: float,
    periodicidad: str,
    anos: int,
    coste_de_oportunidad_anual: float | None = None,
    procedencia: str = "",
) -> CosteDeGarantia:
    """Cuánto cuesta mantener viva una garantía, y si sale mejor que inmovilizar el dinero.

    `coste_de_oportunidad_anual` es opcional a propósito: el coste del capital es de cada
    promotor, y suponerle uno para decidir por él sería impertinente además de inexacto.
    Sin ese dato, el módulo calcula pero no se pronuncia.
    """
    if periodicidad not in VECES_AL_ANO:
        raise ValueError(
            f"periodicidad desconocida: '{periodicidad}'. Debe ser una de "
            f"{', '.join(VECES_AL_ANO)}; no se interpreta ninguna otra porque confundirlas "
            f"multiplica el coste por cuatro."
        )

    anual = importe_eur * tasa * VECES_AL_ANO[periodicidad]
    total = anual * anos

    inmovilizar = None
    mas_barata = None
    if coste_de_oportunidad_anual is not None:
        inmovilizar = importe_eur * coste_de_oportunidad_anual * anos
        mas_barata = "poliza" if total < inmovilizar else "inmovilizar"

    return CosteDeGarantia(
        importe_eur=importe_eur,
        tasa=tasa,
        periodicidad=periodicidad,
        anos=anos,
        coste_anual_eur=anual,
        coste_total_eur=total,
        perdida_si_se_ejecuta_eur=importe_eur,
        verificado=bool(procedencia),
        procedencia=procedencia,
        coste_de_inmovilizar_eur=inmovilizar,
        forma_mas_barata=mas_barata,
        aviso="" if procedencia else AVISO_SIN_VERIFICAR,
    )
