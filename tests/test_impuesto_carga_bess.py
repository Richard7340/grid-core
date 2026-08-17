"""Qué se comería del arbitraje de una batería el impuesto sobre la energía de carga.

Un BESS gana la diferencia entre lo que paga por cargar y lo que cobra por descargar. Si
la energía que compra tributa, el impuesto muerde ese margen antes que nada, y muerde dos
veces: sobre el precio de compra y sobre los megavatios que se pierden en el ciclo.

**Esto es un riesgo abierto, no un coste confirmado.** El art. 94.7 de la Ley 38/1992
exime del Impuesto Especial sobre la Electricidad a la energía suministrada a las
instalaciones de producción, transporte y distribución, y NO menciona el almacenamiento.
No hay criterio de Hacienda localizado. Por eso el módulo calcula el impacto pero no
afirma que se pague: sirve para saber cuánto está en juego mientras se aclara.

Y la eficiencia importa más de lo que parece: el impuesto se paga sobre todo lo que entra,
incluida la parte que el ciclo pierde por el camino y nunca se llega a vender.
"""

import pytest

from grid_core.finanzas.impuesto_carga import impacto_en_el_arbitraje


def test_el_impuesto_reduce_el_margen_del_ciclo():
    """Cargar a 30 y vender a 90 deja 60 de spread bruto; el impuesto se lo come en parte."""
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90,
        eficiencia=0.85, tipo_pct=5.11269632,
    )

    assert r.margen_sin_impuesto_eur_mwh > r.margen_con_impuesto_eur_mwh


def test_el_margen_se_calcula_por_megavatio_DESCARGADO_no_cargado():
    """Es lo que de verdad se vende: 1 MWh vendido exigió 1/0,85 MWh comprados."""
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90, eficiencia=0.85, tipo_pct=0,
    )

    # Tolerancia de un céntimo: el módulo redondea a euros, que es lo correcto aquí.
    assert r.margen_sin_impuesto_eur_mwh == pytest.approx(90 - 30 / 0.85, abs=0.01)


def test_el_impuesto_se_paga_tambien_sobre_la_energia_que_el_ciclo_pierde():
    """Se tributa por todo lo que entra, no por lo que sale: la pérdida también paga."""
    perfecta = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90, eficiencia=1.0, tipo_pct=5.11,
    )
    real = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90, eficiencia=0.85, tipo_pct=5.11,
    )

    assert real.impuesto_eur_mwh > perfecta.impuesto_eur_mwh


def test_dice_que_parte_del_margen_se_lleva_el_impuesto():
    """La cifra accionable: si es el 3% da igual, si es el 15% cambia la decisión."""
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90,
        eficiencia=0.85, tipo_pct=5.11269632,
    )

    assert 0 < r.porcentaje_del_margen < 100


def test_con_spreads_estrechos_el_impuesto_pesa_mucho_mas():
    """Un día malo de arbitraje es donde el impuesto puede volver la operación inviable."""
    ancho = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=20, precio_descarga_eur_mwh=120, eficiencia=0.85, tipo_pct=5.11,
    )
    estrecho = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=50, precio_descarga_eur_mwh=70, eficiencia=0.85, tipo_pct=5.11,
    )

    assert estrecho.porcentaje_del_margen > ancho.porcentaje_del_margen


def test_se_respeta_la_cuota_minima_por_megavatio():
    """Ley 38/1992 art. 99.2: 0,5 €/MWh en usos industriales, aunque el % dé menos."""
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=2, precio_descarga_eur_mwh=90,
        eficiencia=0.85, tipo_pct=5.11269632, cuota_minima_eur_mwh=0.5,
    )

    assert r.impuesto_eur_mwh >= 0.5


def test_un_ciclo_que_no_cubre_el_impuesto_se_marca_como_perdedor():
    """Cargar caro y vender barato con impuesto encima: hay que verlo, no ocultarlo."""
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=80, precio_descarga_eur_mwh=85, eficiencia=0.85, tipo_pct=5.11,
    )

    assert r.margen_con_impuesto_eur_mwh < 0
    assert r.rentable is False


def test_el_modulo_dice_que_esto_no_esta_confirmado():
    """No hay criterio de Hacienda: el módulo mide el riesgo, no afirma el coste."""
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90, eficiencia=0.85, tipo_pct=5.11,
    )

    assert r.confirmado is False
    assert "94.7" in r.aviso or "no menciona" in r.aviso.lower()


def test_con_tipo_cero_el_impacto_es_nulo_y_sirve_de_escenario_base():
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90, eficiencia=0.85, tipo_pct=0,
    )

    assert r.impuesto_eur_mwh == 0
    assert r.porcentaje_del_margen == 0


def test_una_eficiencia_imposible_no_se_admite():
    with pytest.raises(ValueError, match="eficiencia"):
        impacto_en_el_arbitraje(
            precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90, eficiencia=1.5, tipo_pct=5,
        )


def test_el_impuesto_no_es_recuperable():
    """No funciona como el IVA: se queda como coste del ciclo."""
    r = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=30, precio_descarga_eur_mwh=90, eficiencia=0.85,
    )

    assert r.recuperable is False
    assert "no es recuperable" in r.aviso_recuperacion.lower()


def test_la_base_es_el_importe_facturado_y_no_los_megavatios():
    """Art. 97: escala con el PRECIO de la hora de carga, no con el volumen."""
    barata = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=15, precio_descarga_eur_mwh=90, eficiencia=0.85,
    )
    cara = impacto_en_el_arbitraje(
        precio_carga_eur_mwh=45, precio_descarga_eur_mwh=90, eficiencia=0.85,
    )

    assert cara.impuesto_eur_mwh > barata.impuesto_eur_mwh
