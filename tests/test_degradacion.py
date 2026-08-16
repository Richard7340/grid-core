"""Degradación de equipos y coste de los avales.

Dos cosas que un modelo sin experiencia se salta y que cambian el resultado:

- **Los equipos pierden rendimiento.** Una fotovoltaica produce menos cada año y una
  batería pierde capacidad con los ciclos. Modelar veinticinco años con la producción del
  primero infla los ingresos de forma acumulativa.
- **Los avales cuestan.** No inmovilizan el capital: se paga una prima anual al avalista
  sobre el importe garantizado, desde que se solicita el acceso hasta la puesta en marcha.
"""

import pytest

from grid_core.finanzas.degradacion import (
    DEGRADACION,
    coste_avales,
    produccion_del_anio,
)


def test_cada_tecnologia_declara_su_degradacion_y_de_donde_sale():
    for tecnologia, ficha in DEGRADACION.items():
        assert ficha.fuente, f"{tecnologia} no dice de dónde sale su tasa"


def test_el_primer_anio_produce_lo_nominal():
    assert produccion_del_anio("FV", nominal=1000, anio=1) == pytest.approx(1000)


def test_la_produccion_baja_cada_anio():
    primero = produccion_del_anio("FV", nominal=1000, anio=1)
    decimo = produccion_del_anio("FV", nominal=1000, anio=10)

    assert decimo < primero


def test_a_veinticinco_anios_la_perdida_es_grande():
    """El motivo de que esto no se pueda ignorar: no es un ajuste de decimales."""
    final = produccion_del_anio("FV", nominal=1000, anio=25)

    assert final < 900


def test_la_bateria_se_degrada_mas_rapido_que_la_fotovoltaica():
    """Una batería pierde capacidad con los ciclos, y eso pesa mucho más."""
    fv = produccion_del_anio("FV", nominal=1000, anio=10)
    bess = produccion_del_anio("BESS", nominal=1000, anio=10)

    assert bess < fv


def test_una_tecnologia_sin_degradacion_declarada_no_se_asume_perfecta():
    """Asumir cero degradación es asumir que el equipo dura igual toda la vida."""
    with pytest.raises(KeyError):
        produccion_del_anio("FUSION", nominal=1000, anio=5)


def test_el_aval_cuesta_una_prima_anual_no_inmoviliza_el_capital():
    """Es una póliza: se paga un porcentaje del importe garantizado cada año."""
    coste = coste_avales(importe_avalado=1_000_000, prima_anual=0.01, anios=3)

    assert coste == pytest.approx(30_000)


def test_el_coste_del_aval_crece_con_los_anios_de_tramitacion():
    """Y por eso un proyecto que tarda cinco años en tramitarse cuesta más que uno de dos,
    aunque el activo sea idéntico."""
    rapido = coste_avales(1_000_000, prima_anual=0.01, anios=2)
    lento = coste_avales(1_000_000, prima_anual=0.01, anios=5)

    assert lento > rapido * 2


def test_la_prima_no_tiene_valor_por_defecto():
    """Depende del avalista y del riesgo de cada promotor: ponerle un número de oficio
    sería inventarse un coste financiero."""
    import inspect

    firma = inspect.signature(coste_avales)
    assert firma.parameters["prima_anual"].default is inspect.Parameter.empty
