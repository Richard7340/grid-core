import pytest

from grid_core.ingesta.validacion import LoteInvalido, validar


def test_un_lote_normal_pasa():
    validar(filas=3000, filas_mes_anterior=3030, columnas_ausentes=[])


def test_rechaza_una_caida_brusca_de_registros():
    with pytest.raises(LoteInvalido) as error:
        validar(filas=200, filas_mes_anterior=3030, columnas_ausentes=[])

    assert "200" in str(error.value)


def test_acepta_una_variacion_razonable():
    validar(filas=2800, filas_mes_anterior=3030, columnas_ausentes=[])


def test_rechaza_columnas_ausentes():
    with pytest.raises(LoteInvalido) as error:
        validar(filas=3000, filas_mes_anterior=3030, columnas_ausentes=["capacidad_disponible_mw"])

    assert "capacidad_disponible_mw" in str(error.value)


def test_rechaza_un_lote_vacio():
    with pytest.raises(LoteInvalido):
        validar(filas=0, filas_mes_anterior=0, columnas_ausentes=[])


def test_el_primer_mes_no_tiene_con_que_comparar():
    validar(filas=3000, filas_mes_anterior=None, columnas_ausentes=[])
