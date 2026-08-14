from pathlib import Path

from grid_core.ingesta.ree import cabecera_aplanada, filas_de_capacidad

FIXTURES = Path(__file__).parent / "fixtures"
NUEVO = FIXTURES / "ree_2026_08_generacion.xlsx"
VIEJO = FIXTURES / "ree_2026_02_generacion_formato_viejo.xlsx"


def test_aplana_los_tres_niveles_del_formato_nuevo():
    claves = cabecera_aplanada(NUEVO.read_bytes())

    assert any("margen" in c and "total" in c and "mges" in c for c in claves)
    assert any("criterios_limitantes" in c and "mpe" in c for c in claves)


def test_encuentra_el_nombre_del_nudo_en_ambos_formatos():
    for fichero in (NUEVO, VIEJO):
        claves = cabecera_aplanada(fichero.read_bytes())
        assert any("nombre_y_tension_del_nudo" in c for c in claves)


def test_el_formato_nuevo_tiene_mas_columnas_que_el_viejo():
    assert len(cabecera_aplanada(NUEVO.read_bytes())) > len(cabecera_aplanada(VIEJO.read_bytes()))


def test_lee_las_filas_de_datos_con_sus_claves():
    filas = filas_de_capacidad(NUEVO.read_bytes())

    assert len(filas) > 5
    primera = filas[0]
    assert any(v == "ABADES 400" for v in primera.values())


def test_las_filas_del_formato_viejo_tambien_se_leen():
    filas = filas_de_capacidad(VIEJO.read_bytes())

    assert len(filas) > 5
