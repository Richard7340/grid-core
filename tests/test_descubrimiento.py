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


def test_se_puede_preferir_xlsx_sobre_csv():
    """REE publica los dos, pero solo el Excel trae las hojas de Leyenda y Zonas,
    que son las que explican el dato y dicen qué nudos comparten capacidad."""
    enlaces = enlaces_de_capacidad(HTML, BASE, preferir="xlsx")

    assert enlaces["2026-08"].endswith(".xlsx")


def test_por_defecto_sigue_prefiriendo_csv():
    enlaces = enlaces_de_capacidad(HTML, BASE)

    assert enlaces["2026-08"].endswith(".csv")


def test_si_solo_hay_un_formato_lo_coge_igual():
    enlaces = enlaces_de_capacidad(HTML, BASE, preferir="xlsx")

    # julio y enero solo están publicados en CSV en el fixture
    assert enlaces["2026-07"].endswith(".csv")


# ── i-DE ────────────────────────────────────────────────────────────────────
# Sus enlaces no llevan extensión: cuelgan de rutas Liferay como
# /documents/d/guest/2026_08_03_r1-001_generacion-1-. El formato lo declara el
# icono que va dentro del enlace, no el nombre.

HTML_IDE = (FIXTURES / "ide_pagina_generacion.html").read_text(encoding="utf-8")
BASE_IDE = "https://www.i-de.es"


def test_encuentra_los_enlaces_de_ide_aunque_no_tengan_extension():
    enlaces = enlaces_de_capacidad(HTML_IDE, BASE_IDE)

    assert "2026-08" in enlaces
    assert enlaces["2026-08"] == (
        "https://www.i-de.es/documents/d/guest/2026_08_03_r1-001_generacion-1-"
    )


def test_el_formato_de_ide_lo_dice_el_icono_no_el_nombre():
    """Las tres variantes de un mes se distinguen solo por el icono: pdf, csv o xlsx.
    Pedir xlsx tiene que traer el enlace sin sufijo, que es el Excel."""
    enlaces = enlaces_de_capacidad(HTML_IDE, BASE_IDE, preferir="xlsx")

    assert enlaces["2026-08"] == (
        "https://www.i-de.es/documents/d/guest/2026_08_03_r1-001_generacion"
    )


def test_no_se_queda_con_el_pdf_del_mapa():
    """El PDF es el mapa dibujado, no una tabla: no se puede ingerir. Junio solo está
    publicado en PDF, así que ese mes sencillamente no está disponible."""
    enlaces = enlaces_de_capacidad(HTML_IDE, BASE_IDE)

    assert "2025-06" not in enlaces
    assert "pdf" not in enlaces["2026-08"]
    assert "pdf" not in enlaces["2026-07"]


def test_recoge_el_mes_publicado_bajo_otra_razon_social():
    """Noviembre de 2025 salió como r1-009 en vez de r1-001. Filtrar por el código de
    la distribuidora habría perdido el mes entero."""
    enlaces = enlaces_de_capacidad(HTML_IDE, BASE_IDE)

    assert "2025-11" in enlaces
    assert "r1-009" in enlaces["2025-11"]


def test_ignora_los_pdf_de_normativa_con_fecha_en_el_nombre():
    enlaces = enlaces_de_capacidad(HTML_IDE, BASE_IDE)

    assert "MapaDeCapacidad" not in str(enlaces)
