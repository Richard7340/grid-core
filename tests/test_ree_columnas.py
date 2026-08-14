from pathlib import Path

from grid_core.ingesta.ree import buscar_columna, cabecera_aplanada

FIXTURES = Path(__file__).parent / "fixtures"
NUEVO = (FIXTURES / "ree_2026_08_generacion.xlsx").read_bytes()
VIEJO = (FIXTURES / "ree_2026_02_generacion_formato_viejo.xlsx").read_bytes()


def test_encuentra_el_margen_de_generacion_mges():
    claves = cabecera_aplanada(NUEVO)
    columna = buscar_columna(claves, ["margen", "total", "generacion", "mges"])

    assert columna is not None


def test_distingue_generacion_mges_de_generacion_mpe():
    claves = cabecera_aplanada(NUEVO)
    mges = buscar_columna(claves, ["margen", "total", "generacion", "mges"])
    mpe = buscar_columna(claves, ["margen", "total", "generacion", "mpe"])

    assert mges != mpe
    assert mges is not None and mpe is not None


def test_distingue_generacion_de_almacenamiento():
    claves = cabecera_aplanada(NUEVO)
    gen = buscar_columna(claves, ["margen", "total", "generacion", "mges"])
    alm = buscar_columna(claves, ["margen", "total", "almacenamiento", "mges"])

    assert gen != alm


def test_encuentra_el_criterio_limitante():
    claves = cabecera_aplanada(NUEVO)

    assert buscar_columna(claves, ["criterios_limitantes", "generacion", "mpe"]) is not None


def test_devuelve_none_si_la_columna_no_existe():
    claves = cabecera_aplanada(VIEJO)

    assert buscar_columna(claves, ["columna", "inventada", "que", "no", "existe"]) is None


def test_el_nombre_del_nudo_esta_en_ambos_formatos():
    for contenido in (NUEVO, VIEJO):
        claves = cabecera_aplanada(contenido)
        assert buscar_columna(claves, ["nombre_y_tension_del_nudo"]) is not None
