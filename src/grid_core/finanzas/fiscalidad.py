"""Los impuestos que gravan un proyecto, y dónde cae cada uno en el flujo de caja.

Un tributo mal colocado hace más daño que uno olvidado. El ICIO se paga UNA VEZ, al pedir
la licencia; el canon eólico se paga TODOS LOS AÑOS por cada aerogenerador, sople o no el
viento; y el IVPEE muerde el ingreso, así que crece con la producción. Meterlos todos como
"un porcentaje de algo" da una TIR que no se parece a la realidad.

Por eso la pieza central de este módulo no es el tipo impositivo sino la BASE: sobre qué
se calcula y con qué periodicidad. De ahí sale si el tributo entra en el CAPEX, en el OPEX
fijo o en el OPEX variable, que es lo único que el motor financiero necesita saber para
colocarlo bien:

    inversión / ejecución material  →  pago único   →  CAPEX
    por elemento físico             →  anual        →  OPEX FIJO
    ingresos / producción           →  anual        →  OPEX VARIABLE

Y un cuidado que viene de haberlo visto en otras capas: hay tributos que se citan como
vigentes y no lo están, sea porque un decreto-ley los suspendió o porque un tribunal los
anuló. Se guardan marcados, con el motivo, en vez de borrarlos: así no vuelven por inercia
y, si se reactivan, están donde se dejaron.
"""

from dataclasses import dataclass, field

# Dónde cae cada base dentro del modelo financiero.
# Aragón grava la FV por hectárea vallada y La Rioja también: la superficie es una base
# tan real como el número de aerogeneradores, y cae igual en el OPEX fijo. Estos tributos
# NO se diluyen en un año malo, y por eso machacan justo el escenario P90.
DESTINO = {
    "inversion": "capex",
    "ejecucion_material": "capex",
    "por_elemento": "opex_fijo",
    "superficie": "opex_fijo",
    "longitud": "opex_fijo",
    "ingresos": "opex_variable",
    "produccion": "opex_variable",
}

# Las bases que se calculan multiplicando un importe por unidades físicas, en vez de
# aplicando un porcentaje.
BASES_POR_UNIDAD = ("por_elemento", "superficie", "longitud")

ESTADOS_QUE_NO_SUMAN = ("suspendido", "derogado", "anulado")


@dataclass(frozen=True)
class Tributo:
    """Un impuesto, tasa o canon, con lo que hace falta para colocarlo en el flujo."""

    nombre: str
    ambito: str  # estatal | autonomico | local
    base: str
    periodicidad: str  # unica | anual
    norma: str
    articulo: str
    tipo_pct: float | None = None
    importe_por_unidad_eur: float | None = None
    comunidad: str | None = None
    aplica_a: tuple[str, ...] = ()
    estado: str = "vigente"
    motivo_estado: str = ""
    nota: str = ""
    # Castilla y León exime los cinco primeros años desde la puesta en marcha (art. 53.2.b
    # del DLeg 1/2013). Casi nadie lo modela, y desplaza el coste fuera de la ventana
    # donde más pesa el descuento: cambia la TIR de forma apreciable.
    anos_exentos_desde_puesta_en_marcha: int = 0
    # Tributos con fecha: Galicia cambia de base el 01/01/2027 y la Comunitat Valenciana
    # suprime el suyo para devengos desde esa misma fecha.
    vigente_desde: int | None = None
    vigente_hasta: int | None = None

    def __post_init__(self):
        if not self.norma or not self.articulo:
            raise ValueError(
                f"el tributo '{self.nombre}' no dice de qué norma y artículo sale: sin "
                f"fundamento no entra en un modelo financiero"
            )
        if self.estado in ESTADOS_QUE_NO_SUMAN and not self.motivo_estado:
            raise ValueError(
                f"el tributo '{self.nombre}' está '{self.estado}' pero no dice el motivo. "
                f"Guardar uno anulado sin decir quién lo tumbó invita a volver a usarlo."
            )
        if self.base not in DESTINO:
            raise ValueError(
                f"base desconocida: '{self.base}'. Sin saber sobre qué se calcula no se "
                f"puede colocar en el flujo de caja."
            )

    @property
    def vigente(self) -> bool:
        return self.estado == "vigente"

    @property
    def destino(self) -> str:
        return DESTINO[self.base]


@dataclass
class CosteFiscal:
    unico_eur: float = 0.0
    anual_eur: float = 0.0
    donde_va: dict = field(default_factory=dict)
    aplicados: list = field(default_factory=list)
    no_aplicados: list = field(default_factory=list)
    sin_calcular: list = field(default_factory=list)
    exentos_por_ahora: list = field(default_factory=list)

    @property
    def detalle(self) -> str:
        return (
            f"{len(self.aplicados)} tributos aplicados · "
            f"{len(self.no_aplicados)} no vigentes · "
            f"{len(self.sin_calcular)} sin base para calcular"
        )


def _importe(
    tributo: Tributo,
    inversion_eur: float | None,
    ejecucion_material_eur: float | None,
    ingresos_anuales_eur: float | None,
    produccion_anual_mwh: float | None,
    elementos: int | None,
    superficie_ha: float | None,
    longitud_km: float | None,
) -> float | None:
    """Lo que toca pagar por este tributo, o None si falta el dato para calcularlo."""
    bases = {
        "inversion": inversion_eur,
        "ejecucion_material": ejecucion_material_eur,
        "ingresos": ingresos_anuales_eur,
        "produccion": produccion_anual_mwh,
    }

    if tributo.base in BASES_POR_UNIDAD:
        unidades = {
            "por_elemento": elementos,
            "superficie": superficie_ha,
            "longitud": longitud_km,
        }[tributo.base]
        if unidades is None or tributo.importe_por_unidad_eur is None:
            return None
        return unidades * tributo.importe_por_unidad_eur

    magnitud = bases.get(tributo.base)
    if magnitud is None or tributo.tipo_pct is None:
        return None
    return magnitud * tributo.tipo_pct / 100


def coste_fiscal(
    tributos: list[Tributo],
    inversion_eur: float | None = None,
    ejecucion_material_eur: float | None = None,
    ingresos_anuales_eur: float | None = None,
    produccion_anual_mwh: float | None = None,
    elementos: int | None = None,
    superficie_ha: float | None = None,
    longitud_km: float | None = None,
    tecnologia: str | None = None,
    ano: int | None = None,
    ano_de_operacion: int | None = None,
) -> CosteFiscal:
    """Reparte los tributos entre pago único y coste anual, sin mezclarlos.

    Sumar un pago único con uno recurrente daría una cifra que no significa nada: el
    primero va al CAPEX y el segundo al OPEX, y el modelo financiero los trata distinto.

    Lo que no se puede calcular por falta de base se dice, en vez de contarlo como cero.
    Un tributo omitido en silencio es exactamente lo que infla una TIR.
    """
    resultado = CosteFiscal()

    for tributo in tributos:
        if not tributo.vigente:
            resultado.no_aplicados.append(tributo.nombre)
            continue
        if tributo.aplica_a and tecnologia is not None and tecnologia not in tributo.aplica_a:
            continue

        # Tributos con fecha de entrada o de supresión.
        if ano is not None:
            if tributo.vigente_desde is not None and ano < tributo.vigente_desde:
                continue
            if tributo.vigente_hasta is not None and ano > tributo.vigente_hasta:
                continue

        # Exención temporal desde la puesta en marcha. Sin saber en qué año está el
        # proyecto NO se regala: se asume régimen pleno, que es la lectura prudente.
        if (
            tributo.anos_exentos_desde_puesta_en_marcha
            and ano_de_operacion is not None
            and ano_de_operacion <= tributo.anos_exentos_desde_puesta_en_marcha
        ):
            resultado.exentos_por_ahora.append(tributo.nombre)
            continue

        importe = _importe(
            tributo, inversion_eur, ejecucion_material_eur,
            ingresos_anuales_eur, produccion_anual_mwh, elementos,
            superficie_ha, longitud_km,
        )
        if importe is None:
            resultado.sin_calcular.append(tributo.nombre)
            continue

        if tributo.periodicidad == "unica":
            resultado.unico_eur += importe
        else:
            resultado.anual_eur += importe

        resultado.donde_va[tributo.nombre] = tributo.destino
        resultado.aplicados.append(tributo.nombre)

    return resultado


# ---------------------------------------------------------------------------
# El IVPEE: un calendario, no un porcentaje
# ---------------------------------------------------------------------------
#
# Art. 15 del RDL 18/2026 (BOE-A-2026-14112, convalidado el 23/07/2026), que reescribe el
# art. 8 de la Ley 15/2012: 3,5% en 2027 y 0% desde 2028 «con vigencia indefinida».
#
# Un modelo con el 7% perpetuo —que es lo que lleva casi todo el mercado— INFRAVALORA la
# TIR de cualquier proyecto con puesta en marcha desde 2027. El error de omitir tributos y
# el de inflar este no se compensan: van en líneas distintas y con signos distintos.

TIPOS_IVPEE = {2026: 7.0, 2027: 3.5}
TIPO_IVPEE_DESDE_2028 = 0.0

# Art. 14 del RDL 18/2026: en 2026 la base va minorada por trimestres. Lo que queda sujeto
# es el complemento de la minoración (10% / 100% / 30% / 40%). El segundo trimestre está
# minorado al 100%: no paga nada.
PESOS_TRIMESTRALES_2026 = (0.90, 0.00, 0.70, 0.60)

AVISO_RECORE = (
    "RÉGIMEN RETRIBUTIVO ESPECÍFICO: la DA 5ª del RDL 18/2026 ordena actualizar los "
    "parámetros retributivos «para su adaptación como consecuencia de la reducción del "
    "Impuesto». La rebaja del IVPEE NO se traduce en más TIR: el ahorro se recupera vía "
    "menor retribución. En merchant y PPA sí es del promotor."
)

AVISO_REVERSIBLE = (
    "El 0% desde 2028 es una redacción legal vigente, no una certeza: una ley futura puede "
    "revertirlo, como ya ha ocurrido con las suspensiones y reactivaciones de este mismo "
    "impuesto. Conviene un escenario de sensibilidad con vuelta al 7%."
)

AVISO_2026 = (
    "En 2026 el IVPEE NO es un porcentaje plano: la base va minorada por trimestres, así "
    "que depende del perfil de INGRESO del año (no de la energía). Una planta con "
    "estacionalidad no paga lo mismo que una plana."
)


@dataclass
class Ivpee:
    ano: int
    tipo_pct: float
    cuota_eur: float | None = None
    ahorro_es_del_promotor: bool = True
    norma: str = "Ley 15/2012, art. 8 (redacción del art. 15 del RDL 18/2026)"
    aviso: str = ""


def ivpee_del_ano(
    ano: int,
    ingresos_por_trimestre_eur: tuple[float, float, float, float] | None = None,
    regimen: str = "merchant",
) -> Ivpee:
    """El IVPEE de un ejercicio, con su tipo y su cuota si se dan los ingresos.

    Los ingresos van POR TRIMESTRE a propósito: en 2026 la minoración de la base es
    trimestral, y un total anual no basta para calcularlo. Pedir el desglose evita que el
    módulo promedie por su cuenta y dé una cifra que no le corresponde a ninguna planta.
    """
    tipo = TIPOS_IVPEE.get(ano, TIPO_IVPEE_DESDE_2028)
    es_recore = regimen.upper() == "RECORE"

    avisos = []
    if ano == 2026:
        avisos.append(AVISO_2026)
    if ano >= 2028:
        avisos.append(AVISO_REVERSIBLE)
    if es_recore and tipo < 7.0:
        avisos.append(AVISO_RECORE)

    cuota = None
    if ingresos_por_trimestre_eur is not None:
        pesos = PESOS_TRIMESTRALES_2026 if ano == 2026 else (1.0, 1.0, 1.0, 1.0)
        base = sum(i * p for i, p in zip(ingresos_por_trimestre_eur, pesos))
        cuota = base * tipo / 100

    return Ivpee(
        ano=ano,
        tipo_pct=tipo,
        cuota_eur=cuota,
        # En RECORE el ahorro se lo queda el sistema: la DA 5ª reajusta la retribución.
        ahorro_es_del_promotor=not es_recore,
        aviso=" ".join(avisos),
    )


# ---------------------------------------------------------------------------
# El catálogo cargado desde config/fiscalidad.json
# ---------------------------------------------------------------------------

import json
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[3] / "config" / "fiscalidad.json"


def catalogo() -> dict:
    """Todo el mapa fiscal: tributos, cánones urbanísticos y lo que NO hay que aplicar."""
    return json.loads(FICHERO.read_text(encoding="utf-8"))


def tributos_de(comunidad: str | None = None, ambito: str | None = None) -> list[Tributo]:
    """Los tributos que alcanzan a un proyecto.

    Un tributo autonómico solo aplica en su comunidad; los estatales y la estructura de
    los locales aplican en todas. Se filtra aquí en vez de en el motor para que nadie
    acabe sumando el canon eólico gallego a un parque manchego.
    """
    salida = []
    for t in catalogo()["tributos"]:
        if ambito is not None and t["ambito"] != ambito:
            continue
        if t.get("comunidad") and comunidad is not None and t["comunidad"] != comunidad:
            continue
        salida.append(
            Tributo(
                nombre=t["nombre"],
                ambito=t["ambito"],
                base=t["base"],
                periodicidad=t["periodicidad"],
                norma=t["norma"],
                articulo=t["articulo"],
                tipo_pct=t.get("tipo_pct"),
                importe_por_unidad_eur=t.get("importe_por_unidad_eur"),
                comunidad=t.get("comunidad"),
                aplica_a=tuple(t.get("aplica_a", ())),
                estado=t.get("estado", "vigente"),
                motivo_estado=t.get("motivo_estado", ""),
                nota=t.get("nota", ""),
                anos_exentos_desde_puesta_en_marcha=t.get(
                    "anos_exentos_desde_puesta_en_marcha", 0
                ),
                vigente_desde=t.get("vigente_desde"),
                vigente_hasta=t.get("vigente_hasta"),
            )
        )
    return salida


def no_aplicar() -> list[dict]:
    """Tributos que se citan como vigentes y no lo están, con el porqué.

    Se sirven a propósito: que un promotor vea POR QUÉ no le aplican vale tanto como el
    dato, porque el error de meterlos viene casi siempre de material heredado.
    """
    return catalogo()["no_aplicar"]
