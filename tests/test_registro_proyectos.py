"""El registro de proyectos publicados en boletines autonómicos.

Cada comunidad publica sus proyectos cuando alcanzan una fase, pero nadie los junta.
Reunidos contestan preguntas que hoy solo se responden por intuición: cuánto tarda de
verdad una fotovoltaica en Aragón, si una comunidad ya está saturada, quién resuelve antes.

Lo que este módulo cuida: que un plazo medido con cuatro proyectos NO se presente igual
que uno medido con doscientos.
"""

import pytest

from grid_core.tramitacion.registro import (
    MINIMO_PARA_ESTADISTICA,
    ProyectoPublicado,
    concentracion_por_tecnologia,
    plazo_medido,
)


def _p(**c):
    base = dict(
        comunidad="Aragón", denominacion="FV Los Monegros", tecnologia="FV",
        potencia_mw=50.0, fase="informacion_publica", fecha_publicacion="2024-01-15",
        boletin="BOA", referencia="2024-001",
    )
    base.update(c)
    return ProyectoPublicado(**base)


def test_un_proyecto_necesita_saber_de_que_boletin_sale():
    with pytest.raises(ValueError, match="boletín|boletin"):
        _p(boletin="")


def test_la_concentracion_dice_cuanto_hay_de_cada_tecnologia():
    proyectos = [_p(), _p(referencia="2"), _p(referencia="3", tecnologia="EOL")]

    resultado = concentracion_por_tecnologia(proyectos, "Aragón")

    assert resultado["FV"]["proyectos"] == 2
    assert resultado["EOL"]["proyectos"] == 1


def test_la_concentracion_tambien_suma_potencia():
    """Diez proyectos de 5 MW no saturan como dos de 200."""
    proyectos = [_p(potencia_mw=50.0), _p(referencia="2", potencia_mw=150.0)]

    resultado = concentracion_por_tecnologia(proyectos, "Aragón")

    assert resultado["FV"]["potencia_mw"] == pytest.approx(200.0)


def test_un_plazo_medido_con_pocos_casos_no_es_estadistica():
    """Es la diferencia entre un dato y una anécdota, y hay que decirla."""
    parejas = [(("2024-01-01", "2024-07-01"))]

    resultado = plazo_medido(parejas)

    assert resultado["fiable"] is False
    assert resultado["casos"] == 1


def test_con_casos_suficientes_el_plazo_si_es_fiable():
    parejas = [("2024-01-01", "2024-07-01")] * MINIMO_PARA_ESTADISTICA

    resultado = plazo_medido(parejas)

    assert resultado["fiable"] is True
    assert resultado["mediana_meses"] == pytest.approx(6.0)


def test_el_plazo_usa_la_mediana_y_no_la_media():
    """Un proyecto atascado ocho años dispara la media y no representa a nadie."""
    parejas = [("2024-01-01", "2024-07-01")] * 9 + [("2024-01-01", "2032-01-01")]

    resultado = plazo_medido(parejas)

    assert resultado["mediana_meses"] == pytest.approx(6.0)
    assert resultado["media_meses"] > 12


def test_sin_casos_no_se_devuelve_un_cero():
    resultado = plazo_medido([])

    assert resultado["mediana_meses"] is None
