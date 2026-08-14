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


def test_los_numeros_del_xlsx_se_convierten_bien():
    """El caso que casi se cuela: openpyxl devuelve floats nativos ('10.88'), pero el
    resto del sistema espera el formato de los CSV españoles ('10,88'), donde el punto
    es separador de millares. Sin igualar el formato, 10,88 MW se convertían en 1e+16.
    """
    from grid_core.ingesta.csv_distribuidora import numero

    filas = leer_tabla((FIXTURES / "ufd_generacion_muestra.xlsx").read_bytes())
    valores = [numero(f["capacidad_disponible_mw"]) for f in filas]
    con_capacidad = [v for v in valores if v]

    assert con_capacidad, "el fixture debería traer alguna capacidad no nula"
    assert all(0 <= v < 10_000 for v in con_capacidad), (
        f"capacidades fuera de rango físico: {sorted(con_capacidad)[-3:]}"
    )


def test_las_coordenadas_del_xlsx_tambien_sobreviven():
    from grid_core.ingesta.csv_distribuidora import numero

    filas = leer_tabla((FIXTURES / "ufd_generacion_muestra.xlsx").read_bytes())
    x = numero(filas[0]["coordenada_utm_x"])

    assert 0 < x < 1_000_000, f"UTM X fuera del rango de un huso: {x}"
