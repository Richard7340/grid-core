"""Cuánto se paga por reservar capacidad, y por qué la cifra sube con el tiempo.

La prestación del art. 11 del RDL 7/2026 no es un importe fijo: **crece cada seis meses
que pasan desde que se obtuvo el permiso**. Es un reloj que corre contra el promotor, y
está puesto a propósito — es el mecanismo anti-especulación que sustituye al aval: quien
retiene capacidad sin construir paga cada vez más por retenerla.

Eso cambia el modelo financiero de un proyecto lento. Una demanda que tarda tres años en
arrancar no paga tres veces el primer importe: paga bastante más, porque el factor ha
subido cinco veces por el camino.

Lo que este módulo NO sabe todavía, y lo dice en vez de suponerlo:
- Si el incremento tiene TECHO o sube indefinidamente.
- Qué acto marca exactamente el "inicio de la actividad" que detiene el pago.
- Qué rango de tensión corresponde a cada segmento tarifario.
"""

import pytest

from grid_core.finanzas.prestacion import factor_k, prestacion_mensual


# ---------------------------------------------------------------------------
# El factor sube con el tiempo: es el corazón del mecanismo
# ---------------------------------------------------------------------------

def test_el_factor_de_partida_es_el_de_la_disposicion_transitoria():
    assert factor_k("6.1TD", meses_desde_el_permiso=4) == 0.4
    assert factor_k("6.4TD", meses_desde_el_permiso=4) == 1.5


def test_el_factor_sube_al_cumplirse_los_primeros_seis_meses():
    """6.1TD: 0,4 de partida más 0,2 por el primer semestre cumplido."""
    assert factor_k("6.1TD", meses_desde_el_permiso=6) == pytest.approx(0.6)


def test_el_incremento_se_acumula_semestre_a_semestre():
    """A los dos años son cuatro semestres cumplidos: 0,4 + 4 × 0,2."""
    assert factor_k("6.1TD", meses_desde_el_permiso=24) == pytest.approx(1.2)


def test_cada_segmento_sube_a_su_propio_ritmo():
    """El 6.4TD sube 0,75 por semestre: castiga mucho más retener alta tensión."""
    assert factor_k("6.4TD", meses_desde_el_permiso=24) == pytest.approx(4.5)


def test_un_proyecto_lento_acaba_pagando_varias_veces_lo_inicial():
    """Es el aviso que un promotor necesita antes de dejar dormir un permiso."""
    al_principio = factor_k("6.3TD", meses_desde_el_permiso=0)
    a_los_tres_anos = factor_k("6.3TD", meses_desde_el_permiso=36)

    assert a_los_tres_anos >= al_principio * 3


# ---------------------------------------------------------------------------
# Los tres primeros meses no se pagan
# ---------------------------------------------------------------------------

def test_los_tres_primeros_meses_estan_exentos():
    p = prestacion_mensual("6.2TD", potencia_kw=10_000, meses_desde_el_permiso=2,
                           termino_potencia_eur_kw_ano=20.0)

    assert p.cuota_mensual_eur == 0
    assert p.exento is True


def test_a_partir_del_cuarto_mes_se_paga():
    p = prestacion_mensual("6.2TD", potencia_kw=10_000, meses_desde_el_permiso=4,
                           termino_potencia_eur_kw_ano=20.0)

    assert p.cuota_mensual_eur > 0
    assert p.exento is False


# ---------------------------------------------------------------------------
# El cálculo
# ---------------------------------------------------------------------------

def test_la_cuota_sale_del_termino_de_potencia_por_el_factor_prorrateado():
    """20 €/kW·año × factor 0,6 × 10.000 kW ÷ 12 meses."""
    p = prestacion_mensual("6.2TD", potencia_kw=10_000, meses_desde_el_permiso=4,
                           termino_potencia_eur_kw_ano=20.0)

    assert p.cuota_mensual_eur == pytest.approx(20.0 * 0.6 * 10_000 / 12)


def test_la_cuota_del_mismo_proyecto_es_mayor_dos_anos_despues():
    argumentos = dict(potencia_kw=10_000, termino_potencia_eur_kw_ano=20.0)
    ahora = prestacion_mensual("6.2TD", meses_desde_el_permiso=4, **argumentos)
    despues = prestacion_mensual("6.2TD", meses_desde_el_permiso=28, **argumentos)

    assert despues.cuota_mensual_eur > ahora.cuota_mensual_eur


def test_se_puede_acumular_lo_pagado_a_lo_largo_de_un_desarrollo():
    """Lo que de verdad pregunta un promotor: cuánto me habré dejado hasta arrancar."""
    p = prestacion_mensual("6.2TD", potencia_kw=10_000, meses_desde_el_permiso=0,
                           termino_potencia_eur_kw_ano=20.0, meses_hasta_la_actividad=36)

    assert p.total_acumulado_eur > 0
    assert p.meses_pagados == 33  # 36 menos los 3 exentos


# ---------------------------------------------------------------------------
# Lo que no se sabe, se dice
# ---------------------------------------------------------------------------

def test_avisa_de_que_no_consta_si_el_incremento_tiene_techo():
    p = prestacion_mensual("6.2TD", potencia_kw=10_000, meses_desde_el_permiso=60,
                           termino_potencia_eur_kw_ano=20.0)

    assert "techo" in p.aviso.lower()


def test_un_segmento_desconocido_no_se_adivina():
    with pytest.raises(KeyError, match="9.9TD"):
        factor_k("9.9TD", meses_desde_el_permiso=4)


def test_el_termino_de_potencia_es_un_dato_de_entrada_y_no_se_inventa():
    """Lo publica la CNMC y cambia cada año: el módulo no lleva un número dentro."""
    with pytest.raises(TypeError):
        prestacion_mensual("6.2TD", potencia_kw=10_000, meses_desde_el_permiso=4)
