from pathlib import Path

from grid_core.ingesta.descubrimiento import enlaces_de_capacidad, periodo_de

FIXTURES = Path(__file__).parent / "fixtures"
HTML = (FIXTURES / "edist_pagina_generacion.html").read_text(encoding="utf-8")
BASE = "https://www.edistribucion.com"


def test_extrae_el_periodo_de_un_nombre_de_fichero():
    assert periodo_de("2026_08_03_R1299_generación.csv") == "2026-08"
    assert periodo_de("2026_01_05_R1299_generación.csv") == "2026-01"


def test_periodo_devuelve_none_si_no_hay_fecha():
    assert periodo_de("normativa.pdf") is None


def test_encuentra_los_csv_y_descarta_el_resto():
    enlaces = enlaces_de_capacidad(HTML, BASE)

    assert set(enlaces) == {"2026-08", "2026-07", "2026-01"}
    assert enlaces["2026-08"].endswith(".csv")
    assert "normativa" not in str(enlaces)


def test_devuelve_urls_absolutas():
    enlaces = enlaces_de_capacidad(HTML, BASE)

    assert enlaces["2026-08"].startswith("https://www.edistribucion.com/")


def test_prefiere_csv_sobre_xlsx():
    enlaces = enlaces_de_capacidad(HTML, BASE)

    assert enlaces["2026-08"].endswith(".csv")
