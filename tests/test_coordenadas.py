import pytest

from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84


def test_convierte_huso_30():
    lon, lat = utm_a_wgs84(499100.028809514, 4770106.21764367, 30)

    assert round(lat, 4) == 43.0837
    assert round(lon, 4) == -3.0111


def test_convierte_huso_29():
    lon, lat = utm_a_wgs84(550000.0, 4750000.0, 29)

    assert -9.5 < lon < -6.0
    assert 42.0 < lat < 43.5


def test_convierte_huso_31():
    lon, lat = utm_a_wgs84(400000.0, 4600000.0, 31)

    assert 0.0 < lon < 3.5
    assert 41.0 < lat < 42.5


def test_rechaza_huso_fuera_de_espana():
    with pytest.raises(HusoDesconocido):
        utm_a_wgs84(400000.0, 4600000.0, 45)


def test_rechaza_coordenadas_no_numericas():
    with pytest.raises(TypeError):
        utm_a_wgs84(None, 4600000.0, 30)
