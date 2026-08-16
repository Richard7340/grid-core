"""El flujo de caja de un proyecto y su TIR.

Junta todo lo construido: CAPEX con evacuación, energía degradada año a año, precio
capturado con la curva forward y el PPA si lo hay, OPEX, peajes y avales.

Dos cosas que este módulo se niega a hacer:

- **Calcular una TIR con datos incompletos.** Si falta el CAPEX, no hay TIR. Devolver una
  cifra igualmente sería el peor resultado posible, porque parece un dato.
- **Devolver una TIR cuando el proyecto nunca recupera la inversión.** Ahí no existe tasa
  que iguale el valor, y fingir un número negativo bonito engaña.
"""

import pytest

from grid_core.finanzas.flujo_caja import Proyecto, calcular_tir, flujo_de_caja, van


def _proyecto(**cambios) -> Proyecto:
    base = dict(
        potencia_mw=10.0,
        energia_mwh_anio=20_000.0,
        capex_eur=8_380_000.0,
        opex_eur_anio=200_000.0,
        precio_eur_mwh=[55.0] * 25,
        degradacion_anual=0.025,
        anios=25,
    )
    base.update(cambios)
    return Proyecto(**base)


def test_el_flujo_empieza_con_el_capex_en_negativo():
    flujo = flujo_de_caja(_proyecto())

    assert flujo[0] < 0
    assert flujo[0] == pytest.approx(-8_380_000.0)


def test_hay_un_flujo_por_anio_mas_el_inicial():
    flujo = flujo_de_caja(_proyecto(anios=25))

    assert len(flujo) == 26


def test_los_ingresos_bajan_con_la_degradacion():
    """El año 20 produce menos que el 1, así que ingresa menos con el mismo precio."""
    flujo = flujo_de_caja(_proyecto())

    assert flujo[20] < flujo[1]


def test_sin_degradacion_los_flujos_se_mantienen():
    flujo = flujo_de_caja(_proyecto(degradacion_anual=0.0))

    assert flujo[20] == pytest.approx(flujo[1])


def test_el_van_a_tasa_cero_es_la_suma_de_los_flujos():
    flujo = flujo_de_caja(_proyecto())

    assert van(flujo, tasa=0.0) == pytest.approx(sum(flujo))


def test_el_van_baja_al_subir_la_tasa():
    flujo = flujo_de_caja(_proyecto())

    assert van(flujo, tasa=0.10) < van(flujo, tasa=0.02)


def test_la_tir_es_la_tasa_que_anula_el_van():
    flujo = flujo_de_caja(_proyecto())
    tir = calcular_tir(flujo)

    assert van(flujo, tir) == pytest.approx(0.0, abs=1.0)


def test_un_proyecto_ruinoso_da_una_tir_fuertemente_negativa():
    """Matemáticamente la raíz existe, y eso es informativo: no se devuelve None fingiendo
    que no se puede calcular, se devuelve el número malo que es."""
    ruinoso = _proyecto(capex_eur=100_000_000.0)

    tir = calcular_tir(flujo_de_caja(ruinoso))

    assert tir is not None
    assert tir < -0.10


def test_sin_ningun_flujo_positivo_no_hay_tir_que_calcular():
    """Aquí sí: si nunca entra dinero, no existe tasa que iguale nada."""
    assert calcular_tir([-1000.0, -50.0, -50.0]) is None


def test_sin_ninguna_salida_tampoco():
    assert calcular_tir([1000.0, 50.0]) is None


def test_el_precio_puede_variar_cada_anio():
    """Es lo que permite usar la curva forward real en vez de un precio plano."""
    creciente = _proyecto(precio_eur_mwh=[40.0] * 12 + [80.0] * 13)
    plano = _proyecto(precio_eur_mwh=[60.0] * 25)

    assert calcular_tir(flujo_de_caja(creciente)) != calcular_tir(flujo_de_caja(plano))


def test_faltan_precios_para_todos_los_anios_y_se_avisa():
    with pytest.raises(ValueError, match="precio"):
        flujo_de_caja(_proyecto(precio_eur_mwh=[55.0] * 10, anios=25))
