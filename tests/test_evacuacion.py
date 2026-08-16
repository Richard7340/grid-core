"""Coste de la infraestructura de evacuación: línea y posición de subestación.

Es la partida que convierte la distancia al nudo en dinero, y la que hace que un nudo con
capacidad a 12 km no sea la misma oportunidad que uno a 800 metros. Un desarrollador la
tiene en la cabeza desde el primer minuto; el motor tenía que tenerla también.

Los valores son los de referencia oficiales de la Orden IET/2659/2015, que es la que usa
el regulador para retribuir estas inversiones. **Son de 2015**: sirven de referencia
comparable y auditable, no de presupuesto. Quien tenga oferta real debe meterla.
"""

import pytest

from grid_core.finanzas.evacuacion import (
    FUENTE_VUI,
    coste_linea,
    coste_posicion,
    coste_evacuacion,
)


def test_la_fuente_declara_su_orden_y_su_antiguedad():
    assert "IET/2659/2015" in FUENTE_VUI
    assert "2015" in FUENTE_VUI


def test_soterrar_cuesta_mucho_mas_que_ir_en_aereo():
    """Es el orden de magnitud que decide un trazado."""
    aereo = coste_linea(km=10, tension_kv=220, soterrada=False)
    soterrado = coste_linea(km=10, tension_kv=220, soterrada=True)

    assert soterrado > aereo * 4


def test_la_linea_escala_con_la_distancia():
    assert coste_linea(km=20, tension_kv=220) == pytest.approx(2 * coste_linea(km=10, tension_kv=220))


def test_una_linea_de_400_cuesta_mas_por_km_que_una_de_220():
    assert coste_linea(km=10, tension_kv=400) > coste_linea(km=10, tension_kv=220)


def test_la_posicion_de_400_es_mucho_mas_cara_que_la_de_220():
    """Y es lo que hace que conectarse en transporte no sea gratis aunque haya capacidad."""
    assert coste_posicion(400) > coste_posicion(220)


def test_una_posicion_blindada_cuesta_mas_que_una_convencional():
    assert coste_posicion(220, blindada=True) > coste_posicion(220, blindada=False)


def test_el_coste_de_evacuacion_suma_linea_y_posicion():
    total = coste_evacuacion(km=5, tension_kv=220)

    assert total == pytest.approx(coste_linea(5, 220) + coste_posicion(220))


def test_la_evacuacion_pesa_mas_cuanto_mas_lejos_esta_el_nudo():
    """El número que hace que 12 km y 800 metros sean proyectos distintos."""
    cerca = coste_evacuacion(km=0.8, tension_kv=220)
    lejos = coste_evacuacion(km=12, tension_kv=220)

    assert lejos > cerca * 2


def test_no_se_inventa_un_coste_para_una_tension_que_no_esta_tabulada():
    """La orden cubre transporte (220 y 400). Para distribución hacen falta otros valores."""
    with pytest.raises(ValueError, match="tabulad"):
        coste_linea(km=5, tension_kv=66)
