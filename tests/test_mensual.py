"""El ciclo mensual completo: descargar todo, comparar y contar qué ha cambiado."""

import pytest

from grid_core.comandos.mensual import Boletin, redactar_boletin
from grid_core.analisis.diff import Cambio


def _cambio(tipo, nombre, mw, red="distribucion", **extra):
    return Cambio(tipo=tipo, red=red, entidad_id=nombre, nombre=nombre,
                  variacion_mw=mw, ahora=mw, **extra)


def test_un_mes_sin_novedades_lo_dice():
    boletin = Boletin(periodo="2026-08", cambios=[], fuentes_sin_comparacion=set())

    texto = redactar_boletin(boletin)

    assert "sin cambios" in texto.lower()


def test_destaca_las_aperturas_primero():
    boletin = Boletin(periodo="2026-08", cambios=[
        _cambio("cierra", "SE CIERRA", -50),
        _cambio("abre", "SE ABRE", 120),
    ], fuentes_sin_comparacion=set())

    texto = redactar_boletin(boletin)

    assert texto.index("SE ABRE") < texto.index("SE CIERRA")


def test_avisa_de_la_letra_pequena_de_cada_nudo():
    boletin = Boletin(periodo="2026-08", cambios=[
        _cambio("abre", "CON PEGA", 100, estado_nudo="Concurso"),
    ], fuentes_sin_comparacion=set())

    texto = redactar_boletin(boletin)

    assert "Concurso" in texto


def test_avisa_de_las_fuentes_que_no_publicaron():
    boletin = Boletin(periodo="2026-08", cambios=[],
                      fuentes_sin_comparacion={"R1-002"})

    texto = redactar_boletin(boletin)

    assert "R1-002" in texto
    assert "no publicó" in texto or "no pudo compararse" in texto


def test_separa_transporte_de_distribucion():
    boletin = Boletin(periodo="2026-08", cambios=[
        _cambio("abre", "UN NUDO", 300, red="transporte"),
        _cambio("abre", "UNA SUBESTACION", 40),
    ], fuentes_sin_comparacion=set())

    texto = redactar_boletin(boletin)

    assert "transporte" in texto.lower()
    assert "distribución" in texto.lower()


def test_el_boletin_sabe_si_hay_algo_que_contar():
    assert Boletin(periodo="2026-08", cambios=[], fuentes_sin_comparacion=set()).hay_novedades is False
    assert Boletin(periodo="2026-08", cambios=[_cambio("abre", "X", 10)],
                   fuentes_sin_comparacion=set()).hay_novedades is True
