from pathlib import Path

import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.ingesta.csv_distribuidora import leer_tabla
from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_subestaciones

FIXTURES = Path(__file__).parent / "fixtures"


def _lote(fichero, codigo, servicio):
    filas = leer_tabla((FIXTURES / fichero).read_bytes())
    return filas_a_dominio(filas, MAPEOS[(codigo, servicio)], periodo="2026-08", servicio=servicio)


def test_captura_las_posiciones_cuando_vienen():
    """El fixture real de UFD trae la columna pero, en esta muestra, siempre vacía
    (verificado: 679/679 filas). Se prueba la captura con una fila sintética mínima,
    igual que el resto de campos ya cubiertos por fixtures reales, para no fingir un
    dato que el fichero descargado no tiene.
    """
    fila = {
        "gestor_de_red": "R1-002",
        "subestacion": "TEST01",
        "nombre_subestacion": "Test",
        "posiciones_ocupadas": "3",
        "posiciones_libres": "2",
    }
    lote = filas_a_dominio([fila], MAPEOS[("R1-002", "gen")], periodo="2026-08", servicio="gen")

    assert lote.capacidades[0].posiciones_ocupadas == 3
    assert lote.capacidades[0].posiciones_libres == 2


def test_captura_la_viabilidad_fisica_de_ufd():
    lote = _lote("ufd_generacion_muestra.xlsx", "R1-002", "gen")
    sin_viabilidad = [c for c in lote.capacidades if c.viabilidad_fisica]

    assert sin_viabilidad, "UFD marca parques sin viabilidad física"
    assert "viabilidad" in sin_viabilidad[0].viabilidad_fisica.lower()


def test_captura_el_estado_regulatorio_del_nudo():
    lote = _lote("ufd_generacion_muestra.xlsx", "R1-002", "gen")
    estados = {c.estado_nudo for c in lote.capacidades if c.estado_nudo}

    assert estados, "UFD marca nudos en concurso, NTJ y similares"


def test_captura_el_nudo_cero_y_el_cortocircuito():
    lote = _lote("ufd_generacion_muestra.xlsx", "R1-002", "gen")

    assert any(c.nudo_cero is not None for c in lote.capacidades)
    assert any(c.limitado_scc is not None for c in lote.capacidades)


def test_e_distribucion_no_publica_viabilidad_fisica_y_no_pasa_nada():
    """No todas las distribuidoras publican los mismos campos: ausente es None, no error."""
    lote = _lote("edist_2026_08_generacion.csv", "R1-299", "gen")

    assert all(c.viabilidad_fisica is None for c in lote.capacidades)
    assert any(c.nudo_cero is not None for c in lote.capacidades)


def test_la_demanda_tambien_captura_lo_que_trae():
    lote = _lote("edist_2026_08_demanda.csv", "R1-299", "dem")

    assert any(c.nudo_cero is not None for c in lote.capacidades)


def test_ningun_campo_filtra_filas():
    """La regla del sistema: califican, nunca eliminan. El recuento no cambia."""
    lote = _lote("ufd_generacion_muestra.xlsx", "R1-002", "gen")

    assert len(lote.capacidades) == len(lote.subestaciones)


@pytest.mark.db
def test_los_condicionantes_sobreviven_al_viaje_a_la_base(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [Subestacion(id="S1", distribuidora="R1-002", nombre="X")])
    guardar_capacidad(conn, [Capacidad(
        entidad_id="S1", entidad_tipo="rdd", periodo="2026-08", servicio="gen",
        disponible_mw=10.0, posiciones_libres=2, viabilidad_fisica="Sin viabilidad física",
        estado_nudo="NTJ", nudo_cero=False, limitado_scc=True,
    )])

    with conn.cursor() as cur:
        cur.execute(
            "SELECT posiciones_libres, viabilidad_fisica, estado_nudo, nudo_cero, limitado_scc "
            "FROM red.capacidad WHERE entidad_id = 'S1'"
        )
        assert cur.fetchone() == (2, "Sin viabilidad física", "NTJ", False, True)
