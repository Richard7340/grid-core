from pathlib import Path

from grid_core.ingesta.csv_distribuidora import es_xlsx, leer_tabla

FIXTURES = Path(__file__).parent / "fixtures"


def test_reconoce_un_xlsx_por_su_contenido():
    assert es_xlsx((FIXTURES / "ufd_generacion_muestra.xlsx").read_bytes()) is True


def test_un_csv_no_es_xlsx():
    assert es_xlsx((FIXTURES / "ufd_2026_08_generacion.csv").read_bytes()) is False


def test_lee_un_xlsx_con_las_mismas_claves_que_un_csv():
    filas = leer_tabla((FIXTURES / "ufd_generacion_muestra.xlsx").read_bytes())

    assert len(filas) > 0
    assert filas[0]["gestor_de_red"] == "R1-002"
    assert "capacidad_disponible_mw" in filas[0]


def test_leer_tabla_tambien_traga_csv():
    filas = leer_tabla((FIXTURES / "ufd_2026_08_generacion.csv").read_bytes())

    assert len(filas) == 12
    assert filas[0]["gestor_de_red"] == "R1-002"


def test_el_xlsx_devuelve_los_numeros_como_texto():
    """El resto del sistema espera texto y ya sabe convertir; el XLSX da números nativos."""
    filas = leer_tabla((FIXTURES / "ufd_generacion_muestra.xlsx").read_bytes())

    assert all(isinstance(v, str) for v in filas[0].values())
