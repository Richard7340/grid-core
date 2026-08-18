"""De dónde viene cada dato del sistema y cuándo se actualizó por última vez.

Un motor que cruza red, normativa, códigos técnicos y capas territoriales solo vale lo que
valga el más viejo de sus datos. Si la capacidad es de este mes pero la normativa se
verificó hace dos años, el resultado parece igual de sólido y no lo es.

Este módulo responde tres preguntas que hay que poder hacerle a la plataforma en cualquier
momento: qué tengo, de cuándo es, y qué me falta.

Y una cuarta, que es la que evita que el motor se rompa: **si un dato no está, ¿puede el
usuario aportarlo?** Un criterio sin datos no debe desactivar el motor ni descartar media
España: debe avisar y dejar que quien sepa el valor lo ponga.
"""

import pytest

from grid_core.calidad.procedencia import (
    estado_de_los_datos, fuentes_desactualizadas, resumen_de_frescura,
)

pytestmark = pytest.mark.db


def test_dice_de_donde_viene_cada_familia_de_datos():
    """Red, normativa, códigos de red y capas: las cuatro patas del motor."""
    estado = estado_de_los_datos()

    familias = {e["familia"] for e in estado}
    assert {"red", "juridico", "tecnico", "territorial"} <= familias


def test_cada_fuente_dice_cuando_se_actualizo():
    for e in estado_de_los_datos():
        assert "actualizado_en" in e


def test_cada_fuente_dice_cuantos_datos_tiene():
    """Una fuente registrada pero vacía es peor que una ausente: parece que está."""
    for e in estado_de_los_datos():
        assert e["filas"] is not None


def test_se_distingue_lo_que_se_actualiza_solo_de_lo_que_se_revisa_a_mano():
    """La capacidad llega cada mes; la normativa la verifica una persona leyendo el BOE."""
    estado = estado_de_los_datos()

    cadencias = {e["cadencia"] for e in estado}
    assert "mensual" in cadencias
    assert "manual" in cadencias


def test_se_puede_preguntar_que_esta_desactualizado():
    """Es la pregunta que evita presentar como fresco algo que lleva un año parado."""
    viejas = fuentes_desactualizadas(dias=0)

    assert isinstance(viejas, list)


def test_nada_deberia_estar_desactualizado_mas_de_dos_anios():
    """Si salta, no es un fallo del test: es que hay que ir a actualizar algo."""
    muy_viejas = fuentes_desactualizadas(dias=730)

    assert muy_viejas == [], f"fuentes sin tocar en dos años: {muy_viejas}"


def test_el_resumen_dice_cuantas_fuentes_hay_y_cuantas_vacias():
    resumen = resumen_de_frescura()

    assert resumen["fuentes"] > 0
    assert "vacias" in resumen


def test_una_fuente_vacia_se_marca_como_tal():
    """Superficie disponible está registrada y con cero filas: eso tiene que verse."""
    estado = estado_de_los_datos()

    vacias = [e for e in estado if e["filas"] == 0]
    for e in vacias:
        assert e["estado"] == "vacía"
