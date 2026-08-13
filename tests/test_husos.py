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


def test_deduce_el_huso_29_en_galicia():
    # Fila real de UFD: A Coruña
    huso, lon, lat = deducir_huso(62446.17, 4813073.95, "A Coruña")

    assert huso == 29
    assert 42.5 < lat < 44.0


def test_devuelve_none_si_ningun_huso_cae_en_espana():
    assert deducir_huso(1.0, 1.0, "Almería") == (None, None, None)


def test_funciona_aunque_no_se_conozca_la_provincia():
    huso, lon, lat = deducir_huso(535771.67, 4074262.07, "Provincia Inventada")

    assert huso == 30
