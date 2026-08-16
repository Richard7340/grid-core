"""Contratos de compraventa a plazo dentro del motor.

Un desarrollador profesional casi nunca vende toda su energía a mercado: firma un PPA por
una parte, unos años, a un precio cerrado. Y en hidrógeno, centros de datos o la carga de
un BESS pasa lo simétrico: se compra a plazo para protegerse de que suba.

Lo que este módulo tiene que hacer bien:

- **Cubrir solo una parte.** Un PPA al 70% deja el 30% restante expuesto al mercado, y esa
  mezcla es la que determina el ingreso real.
- **Empezar y acabar cuando toca.** Fuera de sus años, el precio es el de mercado sin más.
- **No confundir comprar con vender.** En un PPA de compra, que el mercado suba es bueno
  para quien lo firmó; en uno de venta, es lo contrario.
"""

import pytest

from grid_core.finanzas.ppa import PPA, precio_efectivo


VENTA = PPA(tipo="venta", precio_eur_mwh=55.0, anio_inicio=2027, anio_fin=2036, cobertura=0.8)
COMPRA = PPA(tipo="compra", precio_eur_mwh=45.0, anio_inicio=2027, anio_fin=2031, cobertura=1.0)


def test_dentro_de_sus_anios_mezcla_ppa_y_mercado():
    """80% a 55 EUR y 20% a los 70 EUR del mercado."""
    resultado = precio_efectivo(2030, precio_mercado=70.0, contratos=[VENTA])

    assert resultado.eur_mwh == pytest.approx(0.8 * 55.0 + 0.2 * 70.0)


def test_antes_de_empezar_todo_va_a_mercado():
    resultado = precio_efectivo(2026, precio_mercado=70.0, contratos=[VENTA])

    assert resultado.eur_mwh == 70.0
    assert resultado.cubierto == 0.0


def test_despues_de_acabar_vuelve_todo_a_mercado():
    """El año siguiente al vencimiento, el proyecto queda expuesto entero."""
    resultado = precio_efectivo(2037, precio_mercado=70.0, contratos=[VENTA])

    assert resultado.eur_mwh == 70.0


def test_una_cobertura_total_aisla_del_mercado():
    resultado = precio_efectivo(2029, precio_mercado=200.0, contratos=[COMPRA])

    assert resultado.eur_mwh == 45.0


def test_un_ppa_de_compra_protege_cuando_el_mercado_sube():
    """Para un electrolizador o un centro de datos, el PPA es un seguro contra subidas."""
    caro = precio_efectivo(2029, precio_mercado=200.0, contratos=[COMPRA])
    barato = precio_efectivo(2029, precio_mercado=20.0, contratos=[COMPRA])

    assert caro.eur_mwh == barato.eur_mwh == 45.0
    assert caro.ahorro_frente_a_mercado > 0
    assert barato.ahorro_frente_a_mercado < 0


def test_se_pueden_solapar_varios_contratos():
    """Es habitual tener dos PPA a la vez con contrapartes distintas."""
    otro = PPA(tipo="venta", precio_eur_mwh=60.0, anio_inicio=2027, anio_fin=2036, cobertura=0.2)

    resultado = precio_efectivo(2030, precio_mercado=70.0, contratos=[VENTA, otro])

    assert resultado.cubierto == pytest.approx(1.0)
    assert resultado.eur_mwh == pytest.approx(0.8 * 55.0 + 0.2 * 60.0)


def test_no_se_puede_cubrir_mas_del_cien_por_cien():
    """Vender dos veces la misma energía no es un PPA, es un error de datos."""
    a = PPA(tipo="venta", precio_eur_mwh=55.0, anio_inicio=2027, anio_fin=2036, cobertura=0.8)
    b = PPA(tipo="venta", precio_eur_mwh=60.0, anio_inicio=2027, anio_fin=2036, cobertura=0.5)

    with pytest.raises(ValueError, match="cobertura"):
        precio_efectivo(2030, precio_mercado=70.0, contratos=[a, b])


def test_no_se_mezclan_compras_con_ventas_en_el_mismo_calculo():
    """Son dos lados distintos del negocio y sumarlos no significa nada."""
    with pytest.raises(ValueError, match="tipo"):
        precio_efectivo(2029, precio_mercado=70.0, contratos=[VENTA, COMPRA])


def test_un_ppa_mal_definido_se_rechaza_al_crearlo():
    with pytest.raises(ValueError):
        PPA(tipo="venta", precio_eur_mwh=55.0, anio_inicio=2036, anio_fin=2027, cobertura=0.8)
