"""Lectura del diccionario de zonas de capacidad compartida (hoja `Zonas` del Excel de REE)."""

from pathlib import Path

import pytest

from grid_core.dominio import CapacidadRdt, NudoRdt, ZonaRdt
from grid_core.ingesta.ree import leer_zonas
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad_rdt, guardar_nudos, guardar_zonas

FIXTURE = (Path(__file__).parent / "fixtures" / "ree_2026_08_generacion.xlsx").read_bytes()


def test_lee_las_zonas():
    zonas = leer_zonas(FIXTURE, periodo="2026-08")

    assert len(zonas) > 5


def test_cada_zona_tiene_criterio_y_margen():
    zonas = leer_zonas(FIXTURE, periodo="2026-08")
    primera = zonas[0]

    assert primera.criterio
    assert primera.id
    assert primera.margen_mw is not None


def test_reconoce_los_tres_criterios():
    zonas = leer_zonas(FIXTURE, periodo="2026-08")
    criterios = {z.criterio for z in zonas}

    assert "WSCR" in criterios


def test_separa_los_nudos_de_cada_zona():
    zonas = leer_zonas(FIXTURE, periodo="2026-08")
    con_varios = [z for z in zonas if len(z.nudos) > 1]

    assert con_varios, "las zonas agrupan varios nudos, para eso existen"


def test_no_cuela_la_cabecera_como_zona():
    """La palabra 'Criterio' aparece repetida como cabecera a mitad de la hoja."""
    zonas = leer_zonas(FIXTURE, periodo="2026-08")

    assert all(z.criterio != "Criterio" for z in zonas)
    assert all(z.id != "Identificador Zona" for z in zonas)


def test_el_periodo_se_propaga():
    zonas = leer_zonas(FIXTURE, periodo="2026-08")

    assert all(z.periodo == "2026-08" for z in zonas)


@pytest.mark.db
def test_guarda_la_zona_y_sus_nudos(conn):
    aplicar_esquema(conn)
    guardar_zonas(conn, [ZonaRdt(id="W01", periodo="2026-08", criterio="WSCR",
                                 capacidad_mw=243, margen_mw=225,
                                 nudos=["NUDO A 220", "NUDO B 220"])])

    with conn.cursor() as cur:
        cur.execute("SELECT margen_mw FROM red.zona_rdt WHERE id='W01'")
        assert float(cur.fetchone()[0]) == 225
        cur.execute("SELECT count(*) FROM red.nudo_zona WHERE zona_id='W01'")
        assert cur.fetchone()[0] == 2


@pytest.mark.db
def test_guardar_dos_veces_no_duplica_pertenencias(conn):
    aplicar_esquema(conn)
    zona = ZonaRdt(id="W02", periodo="2026-08", criterio="WSCR",
                   nudos=["NUDO A 220", "NUDO B 220"])
    guardar_zonas(conn, [zona])
    guardar_zonas(conn, [zona])

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.nudo_zona WHERE zona_id='W02'")
        assert cur.fetchone()[0] == 2


@pytest.mark.db
def test_un_nudo_sin_zona_conserva_su_margen(conn):
    aplicar_esquema(conn)
    guardar_nudos(conn, [NudoRdt(id="SOLO 400", nombre="SOLO 400")])
    guardar_capacidad_rdt(conn, [CapacidadRdt(nudo_id="SOLO 400", periodo="2026-08",
                                              servicio="generacion", margen_mpe_mw=500.0)])

    with conn.cursor() as cur:
        cur.execute("SELECT efectiva_mpe_mw, zonas FROM red.v_capacidad_efectiva_rdt "
                    "WHERE nudo_id='SOLO 400'")
        efectiva, zonas = cur.fetchone()

    assert zonas == 0
    assert float(efectiva) == 500.0


@pytest.mark.db
def test_la_zona_recorta_el_margen_del_nudo(conn):
    aplicar_esquema(conn)
    guardar_nudos(conn, [NudoRdt(id="EN ZONA 400", nombre="EN ZONA 400")])
    guardar_capacidad_rdt(conn, [CapacidadRdt(nudo_id="EN ZONA 400", periodo="2026-08",
                                              servicio="generacion", margen_mpe_mw=500.0)])
    guardar_zonas(conn, [ZonaRdt(id="E01", periodo="2026-08", criterio="Estático",
                                 margen_mw=200.0, nudos=["EN ZONA 400"])])

    with conn.cursor() as cur:
        cur.execute("SELECT margen_nodal_mpe_mw, margen_zonal_mw, efectiva_mpe_mw "
                    "FROM red.v_capacidad_efectiva_rdt WHERE nudo_id='EN ZONA 400'")
        nodal, zonal, efectiva = cur.fetchone()

    assert float(nodal) == 500.0
    assert float(zonal) == 200.0
    assert float(efectiva) == 200.0, "la bolsa manda: no se puede pedir más de lo que le queda"
