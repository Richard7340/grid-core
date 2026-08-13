from pathlib import Path

from grid_core.origen.master_v22 import leer_master

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"


def test_lee_las_subestaciones():
    lote = leer_master(FIXTURE)

    assert len(lote.subestaciones) == 2
    primera = lote.subestaciones[0]
    assert primera.id == "R1001_25740000"
    assert primera.distribuidora == "R1-001"
    assert primera.nombre == "AIALA"
    assert primera.nudo_rdt_id == "AIALA 220"
    assert primera.lat == 43.083669


def test_conserva_la_utm_de_la_que_no_tiene_wgs84():
    lote = leer_master(FIXTURE)
    sin_coords = [s for s in lote.subestaciones if s.id == "R1299_SINCOORD"][0]

    assert sin_coords.tiene_coordenadas is False
    assert sin_coords.utm_x == 300000.0
    assert sin_coords.huso_utm == 30


def test_lee_los_nudos_de_transporte():
    lote = leer_master(FIXTURE)

    assert len(lote.nudos) == 1
    assert lote.nudos[0].id == "AIALA 220"
    assert lote.nudos[0].tension_kv == 220


def test_extrae_la_capacidad_del_esquema_v22():
    lote = leer_master(FIXTURE)
    gen = [c for c in lote.capacidades
           if c.entidad_id == "R1001_25740000" and c.servicio == "gen"]

    assert len(gen) == 1
    assert gen[0].periodo == "2025-12"
    assert gen[0].ocupada_mw == 90.18
    assert gen[0].entidad_tipo == "rdd"


def test_mapea_solicitudes_pendientes_a_pendientes_mw():
    lote = leer_master(FIXTURE)
    dem = [c for c in lote.capacidades
           if c.entidad_id == "R1001_25740000" and c.servicio == "dem"][0]

    assert dem.pendientes_mw == 1.5


FIXTURE_NUDO_REE = Path(__file__).parent / "fixtures" / "master_v22_nudo_ree.json"


def test_avisa_cuando_no_sabe_leer_la_capacidad_de_un_nudo():
    """Los nudos de REE traen un esquema propio (capacidad[periodo][servicio] con
    mges/mpe, margen_total y criterio limitante) que este lector todavía no interpreta.
    Lo importante es que lo CUENTE: un silencio se confunde con un cero, y un cero en
    capacidad de transporte es una decisión de inversión equivocada."""
    lote = leer_master(FIXTURE_NUDO_REE)

    assert lote.capacidades == []
    assert lote.nudos_con_capacidad_no_interpretada == 1
