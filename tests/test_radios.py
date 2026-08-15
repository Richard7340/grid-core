"""Anillos alrededor de una subestación: qué afecta y cuánto suelo queda.

La pregunta que responde: "quiero plantear un BESS aquí; a 1, 3 y 5 km, ¿qué me toca y
qué superficie me queda libre?".

Dos cosas que este módulo hace bien a propósito:

- Trabaja en metros, no en grados. Un radio de 5 km NO son 0,045 grados por igual en toda
  España: a la latitud de Cádiz y a la de Bilbao un grado de longitud mide distinto. Se
  proyecta a ETRS89 / UTM antes de medir.
- Distingue "no hay afección" de "no se pudo comprobar". Si una capa bloqueante no se
  pudo consultar, la superficie libre NO es un número que se pueda enseñar a un fondo.
"""

import pytest

from grid_core.analisis.radios import Anillo, RADIOS_POR_DEFECTO, huso_utm_de, superficie_libre


def test_los_radios_por_defecto_son_los_que_se_usan_al_prospectar():
    assert RADIOS_POR_DEFECTO == (1000, 3000, 5000)


def test_elige_el_huso_utm_segun_donde_esta_el_punto():
    """Medir en grados falsea las distancias: hay que proyectar, y a su huso."""
    assert huso_utm_de(-3.70) == 25830   # Madrid, huso 30
    assert huso_utm_de(-8.41) == 25829   # A Coruña, huso 29
    assert huso_utm_de(2.17) == 25831    # Barcelona, huso 31
    assert huso_utm_de(-15.6) == 25828   # Canarias, huso 28


def test_un_anillo_sin_afecciones_esta_libre_del_todo():
    anillo = Anillo(radio_m=1000, superficie_m2=3_141_593.0)

    resultado = superficie_libre(anillo, afectada_m2=0.0, comprobado=True)

    assert resultado.libre_m2 == pytest.approx(3_141_593.0)
    assert resultado.porcentaje_libre == pytest.approx(100.0)
    assert resultado.es_fiable is True


def test_la_superficie_afectada_se_descuenta():
    anillo = Anillo(radio_m=1000, superficie_m2=1_000_000.0)

    resultado = superficie_libre(anillo, afectada_m2=250_000.0, comprobado=True)

    assert resultado.libre_m2 == pytest.approx(750_000.0)
    assert resultado.porcentaje_libre == pytest.approx(75.0)


def test_si_una_capa_bloqueante_no_se_pudo_comprobar_el_numero_no_es_fiable():
    """El caso que arruina una prefactibilidad: dar un 90% libre cuando en realidad no se
    consultó Red Natura porque su servicio estaba caído."""
    anillo = Anillo(radio_m=5000, superficie_m2=78_539_816.0)

    resultado = superficie_libre(anillo, afectada_m2=0.0, comprobado=False)

    assert resultado.es_fiable is False
    assert resultado.porcentaje_libre is None


def test_una_afeccion_mayor_que_el_anillo_no_da_superficie_negativa():
    """Puede pasar al sumar capas que se solapan si no se unen antes."""
    anillo = Anillo(radio_m=1000, superficie_m2=1_000_000.0)

    resultado = superficie_libre(anillo, afectada_m2=1_500_000.0, comprobado=True)

    assert resultado.libre_m2 == 0.0
    assert resultado.porcentaje_libre == 0.0


def test_la_superficie_del_anillo_se_calcula_de_su_radio():
    assert Anillo.de_radio(1000).superficie_m2 == pytest.approx(3_141_592.65, rel=1e-6)
    assert Anillo.de_radio(5000).superficie_m2 == pytest.approx(78_539_816.34, rel=1e-6)


def test_en_hectareas_porque_es_como_se_habla_de_suelo():
    """Un promotor no piensa en metros cuadrados: piensa en hectáreas."""
    anillo = Anillo(radio_m=1000, superficie_m2=1_000_000.0)

    resultado = superficie_libre(anillo, afectada_m2=400_000.0, comprobado=True)

    assert resultado.libre_ha == pytest.approx(60.0)


def test_el_circulo_se_dibuja_con_suficientes_segmentos():
    """PostGIS aproxima el círculo con polígonos. Con el valor por defecto el buffer de
    5 km sale un 0,6% pequeño, y ese error se colaría entero en el porcentaje libre."""
    from grid_core.analisis.radios import SEGMENTOS_CIRCULO

    assert SEGMENTOS_CIRCULO >= 32
