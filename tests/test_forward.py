"""La curva de precio a futuro: lo cotizado y lo extrapolado, sin confundirlos.

OMIP cotiza futuros anuales de electricidad española hasta diez años vista. Eso NO es una
previsión de nadie: es el precio al que hoy se compra y se vende energía de esos años.
Anclar ahí la primera década de un proyecto es lo más defendible que se puede hacer.

Lo que va más allá del último año cotizado sí es hipótesis nuestra, y por eso se marca.
Un proyecto de 25 años tiene 10 años de mercado y 15 de supuesto, y quien lo lea tiene
derecho a saber dónde está la frontera.
"""

import pytest

from grid_core.mercado.forward import CurvaForward, PrecioAnual, completar_hasta


CURVA = CurvaForward(
    fecha_cotizacion="2026-08-14",
    precios=[
        PrecioAnual(2027, 71.75), PrecioAnual(2028, 57.75), PrecioAnual(2029, 53.70),
        PrecioAnual(2030, 51.10), PrecioAnual(2031, 50.60), PrecioAnual(2032, 49.57),
    ],
)


def test_la_curva_sabe_hasta_donde_esta_cotizada():
    assert CURVA.ultimo_anio_cotizado == 2032


def test_un_precio_dentro_del_rango_es_de_mercado():
    valor = CURVA.precio(2029)

    assert valor.eur_mwh == 53.70
    assert valor.es_cotizado is True


def test_mas_alla_del_ultimo_anio_hay_que_completar():
    """Sin completar, un proyecto de 25 años se quedaría sin precio a partir del décimo."""
    assert CURVA.precio(2040) is None


def test_completar_marca_lo_extrapolado_como_tal():
    completa = completar_hasta(CURVA, 2036)

    cotizados = [p for p in completa.precios if p.es_cotizado]
    supuestos = [p for p in completa.precios if not p.es_cotizado]

    assert len(cotizados) == 6
    assert [p.anio for p in supuestos] == [2033, 2034, 2035, 2036]


def test_la_extrapolacion_parte_del_ultimo_precio_cotizado():
    """No se inventa un nivel: se continúa desde donde el mercado dejó de decir."""
    completa = completar_hasta(CURVA, 2034, crecimiento_anual=0.0)

    assert completa.precio(2033).eur_mwh == pytest.approx(49.57)
    assert completa.precio(2034).eur_mwh == pytest.approx(49.57)


def test_se_puede_aplicar_una_deriva_declarada():
    completa = completar_hasta(CURVA, 2034, crecimiento_anual=0.02)

    assert completa.precio(2033).eur_mwh == pytest.approx(49.57 * 1.02)
    assert completa.precio(2034).eur_mwh == pytest.approx(49.57 * 1.02**2)


def test_la_curva_dice_que_parte_es_mercado_y_que_parte_supuesto():
    """Es la frase que tiene que poder leer un inversor."""
    completa = completar_hasta(CURVA, 2036)

    resumen = completa.procedencia()

    assert "2027" in resumen and "2032" in resumen
    assert "cotiza" in resumen.lower()


def test_no_se_puede_completar_hacia_atras():
    with pytest.raises(ValueError):
        completar_hasta(CURVA, 2030)
