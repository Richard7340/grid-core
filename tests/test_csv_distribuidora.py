from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv, numero

FIXTURES = Path(__file__).parent / "fixtures"


def test_convierte_decimales_con_coma():
    assert numero("535771,67") == 535771.67
    assert numero("0,00") == 0.0


def test_numero_tolera_vacios_y_basura():
    assert numero("") is None
    assert numero(None) is None
    assert numero("   ") is None
    assert numero("no aplica") is None


def test_lee_e_distribucion_en_utf8():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")

    assert len(filas) == 12
    primera = filas[0]
    assert primera["gestor_de_red"] == "R1-299"
    assert primera["nudo_afeccion_rdt"] == "BERJA 220"
    assert primera["provincia"] == "04"
    assert primera["provincia_2"] == "Almería"


def test_lee_ufd_pese_a_las_notas_al_pie():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")

    assert filas[0]["gestor_de_red"] == "R1-002"
    assert filas[0]["coordenada_utm_x"] == "62446,17"
    assert filas[0]["capacidad_disponible_mw"] == "10,88"


def test_lee_el_fichero_viejo_en_latin1():
    filas = leer_csv(FIXTURES / "edist_2025_12_generacion_latin1.csv")

    assert len(filas) >= 10
    assert filas[0]["gestor_de_red"] == "R1-299"
