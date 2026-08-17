"""Caducidad de los permisos de acceso, según el RDL 23/2020.

Un nudo cuya capacidad está ocupada por permisos a punto de caducar no vale lo mismo que
uno con permisos recién otorgados: si el titular no cumple el hito, la capacidad se libera
y vuelve al mercado. Eso no lo dice ningún fichero de capacidad, y sin embargo cambia la
valoración de un nudo más que casi cualquier otra cosa.

Plazos copiados del artículo 1 del Real Decreto-ley 23/2020, de 23 de junio
(BOE-A-2020-6621). El incumplimiento supone caducidad AUTOMÁTICA y ejecución inmediata de
las garantías.
"""

from datetime import date

import pytest

from grid_core.tramitacion.caducidad import (
    FUENTE_HITOS,
    HITOS,
    hitos_de,
    proximo_hito,
    riesgo_de_caducidad,
)


def test_la_fuente_es_la_norma_con_su_boe():
    assert "23/2020" in FUENTE_HITOS
    assert "BOE-A-2020-6621" in FUENTE_HITOS


def test_los_permisos_mas_antiguos_tienen_plazos_mas_exigentes():
    """La norma aprieta más a los permisos viejos, para liberar antes la capacidad que no
    está vinculada a un proyecto maduro."""
    antiguos = hitos_de(date(2015, 6, 1))
    recientes = hitos_de(date(2019, 6, 1))

    assert antiguos["solicitud_autorizacion_previa"] == 3
    assert recientes["solicitud_autorizacion_previa"] == 6


def test_todos_acaban_en_cinco_anios():
    """La explotación definitiva es el hito final en ambas cohortes."""
    for otorgado in (date(2015, 6, 1), date(2019, 6, 1)):
        assert hitos_de(otorgado)["autorizacion_explotacion"] == 60


def test_un_permiso_anterior_a_la_ley_del_sector_electrico_no_tiene_estos_hitos():
    """Los anteriores al 28-12-2013 se rigen por la disposición transitoria octava de la
    Ley 24/2013, no por esta norma."""
    assert hitos_de(date(2010, 1, 1)) == {}


def test_el_proximo_hito_es_el_primero_que_queda_por_delante():
    otorgado = date(2019, 1, 1)

    hito, fecha = proximo_hito(otorgado, hoy=date(2021, 1, 1))

    assert hito == "declaracion_impacto_ambiental"


def test_pasados_todos_los_hitos_no_queda_ninguno():
    otorgado = date(2015, 1, 1)

    assert proximo_hito(otorgado, hoy=date(2030, 1, 1)) == (None, None)


def test_un_permiso_con_el_hito_encima_es_de_riesgo_alto():
    """Su capacidad puede volver al mercado pronto: es una oportunidad para otro."""
    otorgado = date(2019, 1, 1)

    # A tres meses de la declaración de impacto ambiental (25-01-2023).
    assert riesgo_de_caducidad(otorgado, hoy=date(2022, 11, 1)) == "alto"


def test_un_permiso_recien_otorgado_tambien_corre_prisa():
    """Descubierto al probarlo: quien acaba de obtener el acceso solo tiene SEIS meses
    para solicitar la autorización previa. El riesgo alto no es solo de los viejos."""
    assert riesgo_de_caducidad(date(2026, 1, 1), hoy=date(2026, 3, 1)) == "alto"


def test_con_margen_por_delante_el_riesgo_baja():
    """Permiso de 2019 en noviembre de 2023: solo le queda la explotación definitiva, a
    diecinueve meses vista."""
    assert riesgo_de_caducidad(date(2019, 1, 1), hoy=date(2023, 11, 1)) == "bajo"


def test_sin_fecha_de_otorgamiento_no_se_puede_valorar():
    """Los ficheros de capacidad publican agregados por nudo, no permisos individuales
    con su fecha. Inventar una sería fabricar una valoración."""
    assert riesgo_de_caducidad(None, hoy=date(2026, 1, 1)) == "desconocido"
