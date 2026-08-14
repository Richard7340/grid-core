"""Ingesta de la capacidad de la red de transporte de REE."""

import pytest

from grid_core.comandos.transporte import (
    PAGINA_REE,
    urls_candidatas,
)


def test_la_pagina_de_ree_es_la_oficial():
    assert PAGINA_REE.startswith("https://www.ree.es/")


def test_propone_urls_para_un_mes_pasado():
    """Los ficheros viejos siguen en el servidor pero dejan de estar enlazados, así que
    hay que construir la URL. El día de publicación varía entre el 1 y el 5."""
    urls = urls_candidatas("2026-06")

    assert any("2026_06_01_GRT_generacion.xlsx" in u for u in urls)
    assert any("2026_06_05_GRT_generacion.xlsx" in u for u in urls)


def test_incluye_el_patron_viejo_para_meses_anteriores_a_marzo():
    """Hasta febrero de 2026 el fichero se llamaba de otra manera."""
    urls = urls_candidatas("2026-02")

    assert any("Capacidad_de_acceso_a_RdT_ED_02Feb26.xlsx" in u for u in urls)


def test_para_meses_recientes_no_propone_el_patron_viejo():
    urls = urls_candidatas("2026-08")

    assert not any("Capacidad_de_acceso_a_RdT" in u for u in urls)


def test_todas_las_urls_son_del_dominio_de_ree():
    for url in urls_candidatas("2026-05"):
        assert url.startswith("https://www.ree.es/sites/default/files/")
