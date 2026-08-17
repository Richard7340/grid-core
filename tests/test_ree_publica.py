"""Qué se puede saber de los servicios de ajuste SIN el token de ESIOS.

REE mantiene dos vías: ESIOS, que exige token personal, y `apidatos.ree.es`, que es
abierta. La segunda da menos, y el módulo existe en buena parte para dejar claro CUÁNTO
menos: coste y energía con granularidad mensual, sin precio por hora ni por servicio.

La distinción importa porque el error fácil es cargar estos datos, ver que hay miles de
millones en juego y creer que ya se puede modelar un almacenamiento. No se puede: un BESS
no captura la media mensual, captura las horas caras.
"""

import pytest

from grid_core.ingesta.ree_publica import GRANULARIDAD, WIDGETS, Serie, series_de


def test_solo_hay_granularidad_mensual():
    """No es límite nuestro: la API devuelve «datos no disponibles» en horaria y diaria."""
    assert GRANULARIDAD == "month"


def test_un_widget_desconocido_no_se_intenta():
    with pytest.raises(KeyError, match="desconocido"):
        series_de("inventado", None, None)


def test_una_serie_sabe_sumar_y_promediar_sus_valores():
    s = Serie(titulo="coste", valores=[("2025-01", 100.0), ("2025-02", 200.0)])

    assert s.total == 300.0
    assert s.media == 150.0


def test_una_serie_vacia_no_promedia_cero():
    """Cero y «no hay dato» no son lo mismo: devolver 0 sería afirmar que no costó nada."""
    s = Serie(titulo="coste", valores=[])

    assert s.media is None


def test_toda_serie_arrastra_el_aviso_de_para_que_NO_sirve():
    """El error fácil es creer que con esto ya se modela un BESS."""
    s = Serie(titulo="coste", valores=[("2025-01", 100.0)])

    assert "token" in s.aviso.lower()
    assert "media" in s.aviso.lower()


def test_los_widgets_disponibles_estan_declarados():
    assert "coste_servicios_ajuste" in WIDGETS
    assert "energia_gestionada" in WIDGETS
