"""Que lo que entra en la base sea exactamente lo que se verificó, y nada más.

Los ficheros de `config/normativa/` son la fuente: se revisan en git, se discuten y se
corrigen. Este módulo los lee y los deja listos para la base. El riesgo que vigila no es
que falle la carga, sino que entre un dato sin fundamento y luego alguien planifique con
él creyendo que salió de un boletín.
"""

import json
from pathlib import Path

import pytest

from grid_core.tramitacion.carga import (
    CARPETA_NORMATIVA, comunidades_disponibles, leer_ficha, reglas_de_ficha, hitos_de_ficha,
)

FICHAS = sorted(CARPETA_NORMATIVA.glob("*.json"))


def test_hay_fichas_cargadas():
    assert FICHAS, "no hay ninguna ficha de normativa en config/normativa/"


@pytest.mark.parametrize("ruta", FICHAS, ids=lambda r: r.stem)
def test_cada_ficha_es_json_valido_y_dice_su_comunidad(ruta):
    ficha = json.loads(ruta.read_text(encoding="utf-8"))

    assert ficha["comunidad"]
    assert isinstance(ficha["procedimiento_propio"], bool)


@pytest.mark.parametrize("ruta", FICHAS, ids=lambda r: r.stem)
def test_toda_norma_dice_de_donde_sale_y_hasta_donde_se_comprobo(ruta):
    ficha = leer_ficha(ruta)

    for norma in ficha["normas"]:
        assert norma["url"], f"{norma['titulo'][:40]} no tiene URL"
        assert norma["boletin"], f"{norma['titulo'][:40]} no dice su boletín"
        assert norma["verificacion"] in ("texto_boletin", "ficha_oficial", "fuente_secundaria")


@pytest.mark.parametrize("ruta", FICHAS, ids=lambda r: r.stem)
def test_una_norma_no_vigente_explica_quien_la_tumbo(ruta):
    """Guardar una norma anulada sin decir por qué es peor que no guardarla."""
    ficha = leer_ficha(ruta)

    for norma in ficha["normas"]:
        if norma["estado"] != "vigente":
            assert norma.get("motivo_estado"), f"{norma['titulo'][:40]} no dice por qué no vale"


@pytest.mark.parametrize("ruta", FICHAS, ids=lambda r: r.stem)
def test_todo_hito_y_toda_regla_apuntan_a_una_norma_que_existe_en_la_ficha(ruta):
    """Una referencia rota dejaría un plazo huérfano, sin forma de comprobarlo."""
    ficha = leer_ficha(ruta)
    claves = {n["clave"] for n in ficha["normas"]}

    for hito in ficha["hitos"]:
        assert hito["norma"] in claves, f"hito {hito['nombre']} cita una norma inexistente"
    for regla in ficha["reglas"]:
        assert regla["norma"] in claves
    for condicion in ficha["condiciones"]:
        assert condicion["norma"] in claves


@pytest.mark.parametrize("ruta", FICHAS, ids=lambda r: r.stem)
def test_las_reglas_de_la_ficha_se_convierten_en_reglas_validas(ruta):
    """El constructor de Regla exige norma y artículo: si falta, revienta aquí y no en producción."""
    reglas = reglas_de_ficha(leer_ficha(ruta))

    for regla in reglas:
        assert regla.norma and regla.articulo


@pytest.mark.parametrize("ruta", FICHAS, ids=lambda r: r.stem)
def test_los_hitos_de_la_ficha_se_convierten_en_hitos_validos(ruta):
    hitos = hitos_de_ficha(leer_ficha(ruta))

    for hito in hitos:
        assert hito.norma and hito.articulo


def test_una_comunidad_sin_procedimiento_propio_dice_a_donde_remite():
    """Extremadura derogó el suyo: si no dijera a dónde va, quedaría un vacío mudo."""
    extremadura = leer_ficha(CARPETA_NORMATIVA / "extremadura.json")

    assert extremadura["procedimiento_propio"] is False
    assert extremadura["remite_a"]


def test_aragon_tiene_marcada_la_norma_anulada_por_el_constitucional():
    """El Decreto-ley 1/2023 sigue circulando como aplicable y no lo es."""
    aragon = leer_ficha(CARPETA_NORMATIVA / "aragon.json")

    anuladas = [n for n in aragon["normas"] if n["estado"] == "anulada"]
    assert any("1/2023" in n["titulo"] for n in anuladas)


def test_se_pueden_listar_las_comunidades_cargadas():
    disponibles = comunidades_disponibles()

    assert "Castilla y León" in disponibles
    assert "Extremadura" in disponibles
