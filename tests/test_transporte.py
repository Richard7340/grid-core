"""Ingesta de la capacidad de la red de transporte de REE."""

from pathlib import Path

import pytest

from grid_core.comandos.transporte import (
    PAGINA_REE,
    guardar_periodo_de_transporte,
    urls_candidatas,
)
from grid_core.migraciones import aplicar_esquema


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


@pytest.mark.db
def test_cada_fila_de_capacidad_de_transporte_sabe_de_que_carga_viene(conn):
    """Sin `carga_id` no se puede volver al fichero de REE a comparar el número.

    El registro de cargas guardaba fichero, sha256 y fecha, pero las filas no apuntaban
    a él: la auditoría existía y no llegaba al dato. Se anota la carga ANTES de guardar,
    en estado `en_curso`, para tener el id; solo pasa a `ok` cuando el dato ya entró, así
    que un guardado a medias sigue sin contar como periodo cargado.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad_rdt, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    contenido = (Path(__file__).parent / "fixtures" / "ree_2026_08_generacion.xlsx").read_bytes()

    resumen = guardar_periodo_de_transporte(
        conn, contenido=contenido, url="https://www.ree.es/x/2026_08_01_GRT_generacion.xlsx",
        periodo="2026-08",
    )

    assert resumen.capacidades > 0
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad_rdt WHERE carga_id IS NULL")
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT estado FROM red.carga WHERE fuente = 'REE'")
        assert cur.fetchone()[0] == "ok"


@pytest.mark.db
def test_las_zonas_y_los_criterios_vienen_del_mismo_fichero_y_asi_consta(conn):
    """Zonas y criterios salen del mismo Excel que la capacidad, y deben apuntar a él.

    La capacidad EFECTIVA de un nudo es el mínimo entre su margen y el de su zona, así
    que la zona decide tanto como el nudo. Si no se sabe de qué fichero salió, tampoco
    se puede comprobar el número que acaba mandando.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE red.capacidad_rdt, red.margen_criterio_rdt, red.zona_rdt, "
            "red.nudo_zona, red.nudo_rdt, red.carga CASCADE"
        )
    conn.commit()
    contenido = (Path(__file__).parent / "fixtures" / "ree_2026_08_generacion.xlsx").read_bytes()

    guardar_periodo_de_transporte(
        conn, contenido=contenido, url="https://www.ree.es/x/2026_08_01_GRT_generacion.xlsx",
        periodo="2026-08",
    )

    with conn.cursor() as cur:
        for tabla in ("red.zona_rdt", "red.margen_criterio_rdt", "red.nudo_rdt"):
            cur.execute(f"SELECT count(*) FROM {tabla} WHERE carga_id IS NULL")
            assert cur.fetchone()[0] == 0, f"{tabla} tiene filas sin procedencia"
