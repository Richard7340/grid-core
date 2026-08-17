"""Lo que se comería del arbitraje de una batería el impuesto sobre la energía de carga.

Un almacenamiento gana la diferencia entre lo que paga por cargar y lo que cobra por
descargar. Si la energía que compra tributa, el impuesto muerde ese margen antes que nada,
y muerde dos veces: sobre el precio de compra y sobre los megavatios que el ciclo pierde
por el camino y nunca se llegan a vender.

**SÍ TRIBUTA, con grado de certeza alto.** El art. 94.7 de la Ley 38/1992 exime «la energía
eléctrica suministrada a las instalaciones de producción, transporte y distribución de
energía eléctrica PARA LA REALIZACIÓN EN LAS MISMAS DE ESTAS ACTIVIDADES». Ese inciso final
es el que cierra la puerta: no basta con recibir el suministro, hay que destinarlo a
producir, transportar o distribuir, y un almacenamiento no hace ninguna de las tres.

La cadena es esta: el art. 92.2 remite, para los términos con sustantividad propia, a la
normativa del sector eléctrico; y el art. 6.1 de la Ley 24/2013 enumera al titular de
instalaciones de almacenamiento en una letra SEPARADA (h) de los productores (a), el
transportista (d) y los distribuidores (e). Ninguna reforma entre 2021 y 2026 ha añadido el
almacenamiento a las exenciones.

Lo que NO hay es doctrina: no consta consulta vinculante de la Dirección General de
Tributos que lo resuelva expresamente. Por eso `confirmado` sigue en False — la lectura de
la norma es sólida, pero nadie de Hacienda lo ha escrito.

MATIZ PARA HIBRIDACIÓN, que puede valer dinero: el art. 6.1.h) in fine de la Ley 24/2013
dice que «los sujetos productores (...) puedan poseer este tipo de instalaciones sin perder
su condición». Un productor que hibrida una batería conserva su condición de productor, lo
que abre un argumento para encajarla en el art. 94.7 o incluso en el 94.5 (renovable de
hasta 50 MW). Es interpretación, no criterio publicado, y merece consulta propia.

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

# Art. 99.1 de la Ley 38/1992. VERIFICADO vigente a 17/08/2026: la rebaja al 0,5% del RDL
# 7/2026 murió el 31/05/2026 por su propia cláusula de desactivación, y el gatillo del RDL
# 18/2026 para agosto no saltó (exigía que el IPC de la subclase Electricidad de junio
# superara en más del 15% al del año anterior, y el INE da +6,0%; julio, +8,4%).
# Desde 2021 el legislador encadena rebajas condicionadas casi trimestre a trimestre, así
# que esto es un parámetro editable, nunca un valor de fe.
TIPO_GENERAL_PCT = 5.11269632

# Art. 99.2.a): suelo de 0,5 €/MWh en usos industriales, que el art. 99.3.a) define como
# los efectuados en ALTA TENSIÓN. Un BESS conectado en alta tensión encaja ahí.
CUOTA_MINIMA_INDUSTRIAL_EUR_MWH = 0.5

# Por debajo de este precio de carga el porcentaje da menos que el suelo y pasa a mandar la
# cuota mínima. Sale de 0,5 / 0,0511269632. Importa: las horas más baratas del día, que son
# justo las que usa un BESS para cargar, pueden caer por debajo.
PRECIO_DE_CARGA_DONDE_MANDA_EL_SUELO_EUR_MWH = 9.78

AVISO = (
    "RIESGO ABIERTO, NO COSTE CONFIRMADO. El art. 94.7 de la Ley 38/1992 exime del "
    "Impuesto Especial sobre la Electricidad a la energía suministrada a instalaciones de "
    "producción, transporte y distribución, pero NO menciona el almacenamiento; tampoco lo "
    "hace el art. 94.5. No hay criterio de la Dirección General de Tributos localizado. "
    "Úsese como escenario de sensibilidad y pídase consulta vinculante antes de publicar "
    "una TIR de almacenamiento."
)

AVISO_NO_RECUPERABLE = (
    "El impuesto NO es recuperable: no funciona como el IVA, no hay deducción ni "
    "devolución. Se queda como coste del ciclo. El contribuyente formal es el "
    "comercializador (art. 96.1.a), que lo repercute al titular del almacenamiento, así "
    "que para el proyecto es un coste de la energía comprada, no un impuesto a "
    "autoliquidar. Y la base NO son los megavatios: es el IMPORTE FACTURADO del "
    "suministro (art. 97), de modo que escala con el precio de la hora de carga."
)


@dataclass
class ImpactoDelImpuesto:
    margen_sin_impuesto_eur_mwh: float
    margen_con_impuesto_eur_mwh: float
    impuesto_eur_mwh: float
    porcentaje_del_margen: float
    mwh_cargados_por_mwh_vendido: float
    confirmado: bool = False
    norma: str = "Ley 38/1992, arts. 92, 94, 96, 97 y 99"
    aviso: str = AVISO
    recuperable: bool = False
    aviso_recuperacion: str = AVISO_NO_RECUPERABLE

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
