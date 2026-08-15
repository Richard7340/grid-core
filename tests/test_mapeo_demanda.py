from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv
from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio

FIXTURES = Path(__file__).parent / "fixtures"


def test_hay_mapeo_para_cada_distribuidora_y_servicio():
    """Cada distribuidora nombra sus columnas a su manera y generación no usa las mismas
    que demanda, así que el mapeo es por pareja (distribuidora, servicio)."""
    assert set(MAPEOS) == {
        ("R1-001", "gen"), ("R1-001", "dem"),
        ("R1-299", "gen"), ("R1-299", "dem"),
        ("R1-002", "gen"), ("R1-002", "dem"),
        ("CNMC", "gen"), ("CNMC", "dem"),
    }


def test_lee_la_demanda_de_e_distribucion():
    filas = leer_csv(FIXTURES / "edist_2026_08_demanda.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-299", "dem")], periodo="2026-08", servicio="dem")

    assert len(lote.subestaciones) == 12
    sub = lote.subestaciones[0]
    assert sub.id == "R1299_58038225_66"
    assert sub.nombre == "AGUADULC"
    assert sub.provincia == "Almería"


def test_la_demanda_de_e_distribucion_no_trae_nudo_de_transporte():
    filas = leer_csv(FIXTURES / "edist_2026_08_demanda.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-299", "dem")], periodo="2026-08", servicio="dem")

    assert lote.subestaciones[0].nudo_rdt_declarado is None


def test_lee_la_demanda_de_ufd_que_si_trae_nudo():
    filas = leer_csv(FIXTURES / "ufd_2026_08_demanda.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-002", "dem")], periodo="2026-08", servicio="dem")

    assert lote.subestaciones[0].nudo_rdt_declarado is not None


def test_extrae_la_capacidad_firme_de_demanda():
    filas = leer_csv(FIXTURES / "edist_2026_08_demanda.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-299", "dem")], periodo="2026-08", servicio="dem")

    cap = lote.capacidades[0]
    assert cap.servicio == "dem"
    assert cap.entidad_tipo == "rdd"
    assert cap.disponible_mw is not None
    assert cap.ocupada_mw is not None


def test_las_dos_distribuidoras_nombran_distinto_las_admitidas():
    """e-distribución dice 'de acceso firme admitida' y UFD dice 'firme admitida'."""
    assert MAPEOS[("R1-299", "dem")].pendientes != MAPEOS[("R1-002", "dem")].pendientes


def test_generacion_y_demanda_usan_columnas_distintas():
    assert MAPEOS[("R1-299", "gen")].disponible == "capacidad_disponible_mw"
    assert MAPEOS[("R1-299", "dem")].disponible == "capacidad_firme_disponible_mw"
