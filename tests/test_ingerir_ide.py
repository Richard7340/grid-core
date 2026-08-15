"""i-DE necesita presentarse como navegador; las demás fuentes, no.

Va detrás de Akamai Bot Manager, que responde 503 a cualquier cliente que no lo
parezca. El resto de distribuidoras sirven sus ficheros sin poner pegas, y con ellas
seguimos diciendo quiénes somos.
"""

from grid_core.comandos.ingerir import periodos_publicados
from grid_core.ingesta.fuentes import FUENTES


def _espiar_descarga(monkeypatch):
    """Sustituye la descarga y devuelve la lista donde se anotan las cabeceras usadas."""
    vistas = []

    def descargar_falso(url, **kwargs):
        vistas.append(kwargs.get("cabeceras"))
        return b"<html></html>"

    monkeypatch.setattr("grid_core.comandos.ingerir.descargar", descargar_falso)
    return vistas


def test_ide_se_pide_como_navegador(monkeypatch):
    vistas = _espiar_descarga(monkeypatch)

    periodos_publicados(FUENTES["R1-001"], "gen")

    assert vistas[0] is not None
    assert vistas[0]["User-Agent"].startswith("Mozilla/")


def test_tambien_en_la_pagina_de_demanda(monkeypatch):
    vistas = _espiar_descarga(monkeypatch)

    periodos_publicados(FUENTES["R1-001"], "dem")

    assert vistas[0]["User-Agent"].startswith("Mozilla/")


def test_e_distribucion_sigue_diciendo_quienes_somos(monkeypatch):
    vistas = _espiar_descarga(monkeypatch)

    periodos_publicados(FUENTES["R1-299"], "gen")

    assert vistas[0] is None


def test_ufd_tampoco_necesita_disfraz(monkeypatch):
    vistas = _espiar_descarga(monkeypatch)

    periodos_publicados(FUENTES["R1-002"], "gen")

    assert vistas[0] is None
