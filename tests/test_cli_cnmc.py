from grid_core.cli import construir_parser


def test_el_parser_acepta_cnmc():
    args = construir_parser().parse_args(["cnmc"])

    assert args.comando == "cnmc"
    assert args.gestor is None
    assert args.solo_validar is False


def test_cnmc_acepta_un_gestor_concreto():
    args = construir_parser().parse_args(["cnmc", "--gestor", "R1-001"])

    assert args.gestor == "R1-001"


def test_cnmc_acepta_solo_validar():
    args = construir_parser().parse_args(["cnmc", "--solo-validar"])

    assert args.solo_validar is True


import pytest

from grid_core.comandos.cnmc import procesar_cnmc
from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_subestaciones


@pytest.mark.db
def test_repetir_la_carga_no_revienta(conn, monkeypatch):
    """El cron llama al ciclo tres días al mes: la segunda vez no puede petar.

    Antes lanzaba PeriodoYaCargado con traceback, así que dos de cada tres ejecuciones
    mensuales habrían fallado.
    """
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="YA", distribuidora="R1-005", codigo="X", nombre="YA",
                    tension_kv=66, lat=43.4, lon=-3.8),
    ])
    guardar_capacidad(conn, [
        Capacidad(entidad_id="YA", entidad_tipo="rdd", periodo="2026-07",
                  servicio="gen", disponible_mw=10.0),
    ])

    fila = {
        "GESTOR_RED": "R1-005", "SUBESTACION": "YA", "NIVEL_TENSION": 66,
        "COORDENADA_UTM_X": 434000.0, "COORDENADA_UTM_Y": 4808000.0,
        "PROVINCIA": "Cantabria", "MUNICIPIO": "Santander",
        "CAP_DISPONIBLE": 10.0, "CAP_OCUPADA": 0.0,
        "CAP_COMPROMETIDA": 0, "CAP_ADMITIDA_NO_RESUELTA": 0.0,
        "NUDO_AFECCION_RDT": "", "NUDO_LIMITADO_SCC": 0, "NUDO_0": 0,
    }
    monkeypatch.setattr("grid_core.comandos.cnmc.descargar_gestor", lambda *a, **k: [fila])

    resumenes = procesar_cnmc(conn, "R1-005", periodo="2026-07")

    assert [r.estado for r in resumenes] == ["ya_cargado"]


def test_el_comando_cnmc_acepta_el_servicio():
    """La CNMC publica generación y demanda en dos servicios distintos. Sin esto solo
    se cargaba la generación y la demanda de i-DE, Viesgo y E-Redes quedaba en blanco."""
    from grid_core.cli import construir_parser

    args = construir_parser().parse_args(["cnmc", "--servicio", "dem"])

    assert args.servicio == "dem"


def test_por_defecto_carga_generacion():
    from grid_core.cli import construir_parser

    assert construir_parser().parse_args(["cnmc"]).servicio == "gen"
