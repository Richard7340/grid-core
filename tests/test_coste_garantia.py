"""Lo que cuesta PORTAR una garantía, según la forma en que se constituya.

La ley dice cuánto hay que garantizar (40 €/kW) pero no lo que cuesta hacerlo: las
comisiones son libres por mandato de la Orden EHA/2899/2011. Ese número solo sale de
cotizaciones reales, y sin él no se puede comparar poner efectivo con contratar una póliza.

**El riesgo de este módulo es meter una cifra de oídas.** Una comisión del 1,5% anual y
una del 1,5% trimestral se escriben casi igual y se diferencian en cuatro veces. Por eso
la periodicidad es obligatoria y explícita: no hay valor por defecto que adivinar.

Y hay una asimetría que conviene no perder de vista: la forma cambia lo que cuesta
LLEVAR la garantía, no lo que se pierde si te la ejecutan. Ejecutada, el garante repercute
los 40 €/kW enteros al promotor.
"""

import pytest

from grid_core.finanzas.coste_garantia import coste_de_portar


def test_una_comision_anual_se_aplica_una_vez_al_ano():
    c = coste_de_portar(importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=1)

    assert c.coste_anual_eur == 30_000


def test_la_misma_cifra_trimestral_cuesta_cuatro_veces_mas():
    """El error que este módulo existe para evitar."""
    anual = coste_de_portar(importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=1)
    trimestral = coste_de_portar(
        importe_eur=2_000_000, tasa=0.015, periodicidad="trimestral", anos=1
    )

    assert trimestral.coste_anual_eur == anual.coste_anual_eur * 4


def test_la_periodicidad_es_obligatoria_y_no_tiene_valor_por_defecto():
    """Suponerla sería exactamente el error que arruina la comparación."""
    with pytest.raises(TypeError):
        coste_de_portar(importe_eur=2_000_000, tasa=0.015, anos=1)


def test_una_periodicidad_desconocida_no_se_interpreta():
    with pytest.raises(ValueError, match="periodicidad"):
        coste_de_portar(
            importe_eur=2_000_000, tasa=0.015, periodicidad="cada_luna_llena", anos=1
        )


def test_acumula_el_coste_durante_toda_la_vida_de_la_garantia():
    """Cinco años es el plazo ordinario, y el aval corre hasta la cancelación expresa."""
    c = coste_de_portar(importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=5)

    assert c.coste_total_eur == 150_000


def test_compara_la_poliza_con_inmovilizar_el_dinero():
    """La pregunta real: ¿sale más caro pagar la prima o tener el capital parado?"""
    c = coste_de_portar(
        importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=5,
        coste_de_oportunidad_anual=0.08,
    )

    assert c.coste_de_inmovilizar_eur == 800_000  # 2M × 8% × 5 años
    assert c.forma_mas_barata == "poliza"


def test_cuando_la_prima_supera_el_coste_del_capital_gana_inmovilizar():
    c = coste_de_portar(
        importe_eur=2_000_000, tasa=0.015, periodicidad="trimestral", anos=5,
        coste_de_oportunidad_anual=0.03,
    )

    assert c.forma_mas_barata == "inmovilizar"


def test_sin_coste_de_oportunidad_no_se_pronuncia_sobre_cual_conviene():
    """El coste del capital es de cada promotor: no se supone uno."""
    c = coste_de_portar(importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=5)

    assert c.forma_mas_barata is None


def test_el_coste_de_portar_no_es_el_riesgo_de_perderla():
    """Ejecutada, el garante repercute los 40 €/kW enteros: la prima no acota la pérdida."""
    c = coste_de_portar(importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=5)

    assert c.perdida_si_se_ejecuta_eur == 2_000_000


def test_toda_cifra_dice_de_donde_sale():
    c = coste_de_portar(
        importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=5,
        procedencia="cotización de X, 12/2026",
    )

    assert "cotiza" in c.procedencia.lower()


def test_sin_procedencia_la_cifra_se_marca_como_no_verificada():
    """Un número sin origen no debería acabar en un cuaderno de venta sin avisar."""
    c = coste_de_portar(importe_eur=2_000_000, tasa=0.015, periodicidad="anual", anos=5)

    assert c.verificado is False
    assert "cotizaci" in c.aviso.lower()
