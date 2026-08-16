"""La proyección de precio: nuestra hipótesis, separada del dato.

La curva de precio es la variable que más mueve una TIR. Se puede tener la red perfecta,
las capas perfectas y el CAPEX exacto, y si la curva es un invento el resultado es humo
con buena pinta. Por eso este módulo separa tres cosas que no se pueden mezclar:

- lo **medido**: lo que OMIE publicó, que es un hecho
- lo **capturado**: lo que cobra de verdad cada tecnología, que se calcula del anterior
- lo **proyectado**: lo que creemos que pasará, que es una hipótesis nuestra y lo dice

Y una regla: nada de curvas a 25 años sacadas de la nada. Si no hay base para proyectar,
se dice, y el usuario mete la suya.
"""

import pytest

from grid_core.mercado.curva import (
    Escenario,
    factor_de_captura,
    precio_capturado,
    proyectar,
)


def test_una_tecnologia_plana_captura_la_media():
    """Un consumo constante cobra exactamente la media del periodo."""
    precios = [50.0, 100.0, 150.0, 100.0]
    perfil = [1.0, 1.0, 1.0, 1.0]

    assert factor_de_captura(precios, perfil) == pytest.approx(1.0)


def test_producir_cuando_el_precio_baja_captura_menos_que_la_media():
    """Es lo que le pasa a la fotovoltaica: produce a mediodía, cuando hay más oferta y
    el precio cae. Usar la media del mercado le infla los ingresos."""
    precios = [150.0, 50.0, 50.0, 150.0]
    perfil_solar = [0.0, 1.0, 1.0, 0.0]

    assert factor_de_captura(precios, perfil_solar) < 1.0


def test_el_precio_capturado_aplica_el_factor():
    assert precio_capturado(media=100.0, factor=0.85) == pytest.approx(85.0)


def test_un_escenario_declara_su_metodo_y_su_base():
    """Sin decir de dónde sale y sobre qué se calcula, una proyección es una opinión
    disfrazada de dato."""
    escenario = Escenario(
        nombre="central", crecimiento_anual=0.0,
        metodo="media móvil del histórico OMIE, sin tendencia",
        base_dias=227,
    )

    assert escenario.metodo
    assert escenario.base_dias > 0


def test_proyectar_devuelve_un_valor_por_anio():
    escenario = Escenario("central", 0.02, "prueba", 227)

    curva = proyectar(precio_inicial=60.0, anios=5, escenario=escenario)

    assert len(curva) == 5
    assert curva[0] == pytest.approx(60.0)
    assert curva[4] == pytest.approx(60.0 * 1.02**4)


def test_no_se_proyecta_sin_base_suficiente():
    """Con cuatro días de histórico no se puede decir nada de los próximos 25 años."""
    escaso = Escenario("central", 0.02, "prueba", base_dias=4)

    with pytest.raises(ValueError, match="base"):
        proyectar(precio_inicial=60.0, anios=25, escenario=escaso)


def test_una_proyeccion_larga_avisa_de_su_propia_incertidumbre():
    """A 25 años nadie acierta. Lo honesto es que el resultado lo lleve escrito."""
    escenario = Escenario("central", 0.02, "prueba", 227)

    curva = proyectar(precio_inicial=60.0, anios=25, escenario=escenario)

    assert escenario.aviso_incertidumbre(25)
    assert "no" in escenario.aviso_incertidumbre(25).lower()
