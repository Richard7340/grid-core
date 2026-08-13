from grid_core.ingesta.husos import deducir_huso, es_de_espana


def test_un_punto_de_madrid_esta_en_espana():
    assert es_de_espana(-3.70, 40.41) is True


def test_un_punto_del_atlantico_no_lo_esta():
    assert es_de_espana(-30.0, 40.0) is False


def test_canarias_cuenta_como_espana():
    assert es_de_espana(-15.6, 28.1) is True


def test_deduce_el_huso_30_en_almeria():
    # Fila real de e-distribución: Roquetas de Mar
    huso, lon, lat = deducir_huso(535771.67, 4074262.07, "Almería")

    assert huso == 30
    assert 36.5 < lat < 37.5
    assert -3.5 < lon < -1.5


def test_la_comprobacion_geografica_corrige_la_heuristica():
    """Fila real de UFD en A Coruña, y el caso que justifica todo este módulo.

    Galicia está "naturalmente" en el huso 29, así que la heurística por provincia
    propone el 29. Pero UFD publica esa subestación en coordenadas del huso 30: con
    el 29 el punto cae en el Atlántico, a 500 km de la costa. El algoritmo lo detecta
    porque comprueba que el resultado caiga en España, descarta el 29 y acierta con
    el 30. Confiar solo en la provincia habría hundido la subestación en el mar.
    """
    huso, lon, lat = deducir_huso(62446.17, 4813073.95, "A Coruña")

    assert huso == 30
    assert 42.5 < lat < 44.0
    assert -9.0 < lon < -8.0  # A Coruña ciudad está en lon -8.41


def test_devuelve_none_si_ningun_huso_cae_en_espana():
    assert deducir_huso(1.0, 1.0, "Almería") == (None, None, None)


def test_funciona_aunque_no_se_conozca_la_provincia():
    huso, lon, lat = deducir_huso(535771.67, 4074262.07, "Provincia Inventada")

    assert huso == 30
