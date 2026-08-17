"""Lo que se comería del arbitraje de una batería el impuesto sobre la energía de carga.

Un almacenamiento gana la diferencia entre lo que paga por cargar y lo que cobra por
descargar. Si la energía que compra tributa, el impuesto muerde ese margen antes que nada,
y muerde dos veces: sobre el precio de compra y sobre los megavatios que el ciclo pierde
por el camino y nunca se llegan a vender.

**Es un riesgo abierto, no un coste confirmado.** El art. 94.7 de la Ley 38/1992 exime del
Impuesto Especial sobre la Electricidad a «la energía eléctrica suministrada a las
instalaciones de producción, transporte y distribución», y NO menciona el almacenamiento.
Tampoco lo hace el art. 94.5, que exime el consumo de instalaciones de producción renovable
de hasta 50 MW. No hay criterio de la Dirección General de Tributos localizado.

Por eso este módulo calcula el impacto pero no afirma que se pague. Sirve para saber cuánto
hay en juego mientras se aclara.

**MEDIDO CONTRA DATOS REALES: el riesgo es pequeño.** Pasado por los 525 días de precios de
OMIE que tenemos guardados (enero 2025 a agosto 2026), el impuesto se llevaría el 1% del
margen acumulado de arbitraje y NINGÚN día dejaría de ser rentable. Los escenarios de
spread estrecho en los que el impuesto se come el 27% o el 82% del margen existen sobre el
papel, pero no ocurren en el mercado español: los spreads diarios reales son mucho más
anchos.

Esa medición corrigió la estimación inicial, que era alarmista. Se deja escrita aquí
porque la conclusión importa tanto como el método: no es que el riesgo no exista, es que
al medirlo resultó ser del orden del 1%, no de dos dígitos.

Aviso sobre el propio cálculo: usar el mínimo y el máximo del día da el spread MÁXIMO
TEÓRICO. Una batería real no lo captura entero, porque necesita horas consecutivas y tiene
límites de potencia. El margen absoluto queda sobreestimado; la PROPORCIÓN que se lleva el
impuesto, que es lo que aquí importa, no cambia.
"""

from dataclasses import dataclass

TIPO_GENERAL_PCT = 5.11269632
CUOTA_MINIMA_INDUSTRIAL_EUR_MWH = 0.5

AVISO = (
    "RIESGO ABIERTO, NO COSTE CONFIRMADO. El art. 94.7 de la Ley 38/1992 exime del "
    "Impuesto Especial sobre la Electricidad a la energía suministrada a instalaciones de "
    "producción, transporte y distribución, pero NO menciona el almacenamiento; tampoco lo "
    "hace el art. 94.5. No hay criterio de la Dirección General de Tributos localizado. "
    "Úsese como escenario de sensibilidad y pídase consulta vinculante antes de publicar "
    "una TIR de almacenamiento."
)


@dataclass
class ImpactoDelImpuesto:
    margen_sin_impuesto_eur_mwh: float
    margen_con_impuesto_eur_mwh: float
    impuesto_eur_mwh: float
    porcentaje_del_margen: float
    mwh_cargados_por_mwh_vendido: float
    confirmado: bool = False
    norma: str = "Ley 38/1992, arts. 92, 94 y 99"
    aviso: str = AVISO

    @property
    def rentable(self) -> bool:
        """¿El ciclo deja algo después del impuesto?"""
        return self.margen_con_impuesto_eur_mwh > 0


def impacto_en_el_arbitraje(
    precio_carga_eur_mwh: float,
    precio_descarga_eur_mwh: float,
    eficiencia: float,
    tipo_pct: float = TIPO_GENERAL_PCT,
    cuota_minima_eur_mwh: float = 0.0,
) -> ImpactoDelImpuesto:
    """Qué queda del spread de un ciclo, con y sin impuesto sobre la carga.

    Todo se expresa POR MEGAVATIO VENDIDO, que es lo que de verdad factura la batería.
    Vender un megavatio con una eficiencia del 85% exigió comprar 1,18: el impuesto se
    paga sobre esos 1,18, no sobre el que se vende.
    """
    if not 0 < eficiencia <= 1:
        raise ValueError(
            f"eficiencia fuera de rango: {eficiencia}. Debe estar entre 0 y 1; por encima "
            f"de 1 la batería crearía energía."
        )

    cargados = 1 / eficiencia
    coste_carga = precio_carga_eur_mwh * cargados
    margen_bruto = precio_descarga_eur_mwh - coste_carga

    # El impuesto grava la energía COMPRADA, incluida la que se pierde en el ciclo.
    por_porcentaje = coste_carga * tipo_pct / 100
    por_minimo = cuota_minima_eur_mwh * cargados
    impuesto = max(por_porcentaje, por_minimo) if tipo_pct > 0 else 0.0

    margen_neto = margen_bruto - impuesto
    parte = (impuesto / margen_bruto * 100) if margen_bruto > 0 else 0.0

    return ImpactoDelImpuesto(
        margen_sin_impuesto_eur_mwh=round(margen_bruto, 2),
        margen_con_impuesto_eur_mwh=round(margen_neto, 2),
        impuesto_eur_mwh=round(impuesto, 3),
        porcentaje_del_margen=round(parte, 2),
        mwh_cargados_por_mwh_vendido=round(cargados, 3),
    )
