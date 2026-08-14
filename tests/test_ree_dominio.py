from pathlib import Path

from grid_core.ingesta.ree import leer_transporte

FIXTURES = Path(__file__).parent / "fixtures"
NUEVO = (FIXTURES / "ree_2026_08_generacion.xlsx").read_bytes()
VIEJO = (FIXTURES / "ree_2026_02_generacion_formato_viejo.xlsx").read_bytes()


def test_lee_los_nudos():
    lote = leer_transporte(NUEVO, periodo="2026-08")

    assert len(lote.nudos) > 5
    assert any(n.id == "ABADES 400" for n in lote.nudos)


def test_extrae_la_tension_del_nombre():
    lote = leer_transporte(NUEVO, periodo="2026-08")
    abades = [n for n in lote.nudos if n.id == "ABADES 400"][0]

    assert abades.tension_kv == 400
    assert abades.nombre == "ABADES 400"


def test_genera_capacidad_para_los_dos_servicios():
    lote = leer_transporte(NUEVO, periodo="2026-08")
    servicios = {c.servicio for c in lote.capacidades}

    assert servicios == {"generacion", "almacenamiento"}


def test_separa_mges_de_mpe():
    """ABADES 400 en agosto de 2026: 906 MW para MGES pero solo 428 para MPE."""
    lote = leer_transporte(NUEVO, periodo="2026-08")
    gen = [c for c in lote.capacidades
           if c.nudo_id == "ABADES 400" and c.servicio == "generacion"][0]

    assert gen.margen_mges_mw == 906
    assert gen.margen_mpe_mw == 428
    assert gen.limitante_mpe == "WSCR_Nudo"


def test_el_formato_viejo_tambien_se_lee():
    lote = leer_transporte(VIEJO, periodo="2026-02")

    assert len(lote.nudos) > 5
    assert lote.capacidades


def test_avisa_de_las_columnas_que_no_encontro():
    lote = leer_transporte(VIEJO, periodo="2026-02")

    assert isinstance(lote.columnas_no_encontradas, list)
