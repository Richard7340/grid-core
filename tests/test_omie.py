"""Precios del mercado diario, publicados por OMIE.

Dos cosas se comprobaron contra el propio OMIE antes de escribir esto, porque
equivocarse en cualquiera de las dos mete un error sistemático en todos los modelos:

- **El fichero trae 96 periodos, no 24.** El mercado ibérico casa en tramos de 15
  minutos. Quien asuma horas leerá mal el día entero.
- **La quinta columna es Portugal y la sexta es España.** Contrastado con las series
  etiquetadas del portal en cuatro periodos del 14 de agosto de 2026, día en que los dos
  sistemas se desacoplaron y por tanto son distinguibles.
"""

import pytest

from grid_core.mercado.omie import PERIODOS_DIA, media_diaria, precio_de_periodo, leer_marginal

# Recorte real del fichero marginalpdbc_20260814.1, con periodos acoplados y desacoplados.
FICHERO = """MARGINALPDBC;
2026;08;14;1;184.02;184.02;
2026;08;14;36;130.19;127.13;
2026;08;14;40;130.19;100.27;
2026;08;14;96;166.99;166.99;
*
"""


def test_el_dia_tiene_96_periodos_de_quince_minutos():
    assert PERIODOS_DIA == 96


def test_lee_los_precios_con_su_fecha_y_periodo():
    precios = leer_marginal(FICHERO)

    assert len(precios) == 4
    assert precios[0].fecha.isoformat() == "2026-08-14"
    assert precios[0].periodo == 1


def test_la_sexta_columna_es_espana_y_la_quinta_portugal():
    """Comprobado contra el portal de OMIE en un día de desacople. Si se invierte, todos
    los modelos financieros usarían el precio portugués sin que nadie lo note."""
    precios = leer_marginal(FICHERO)
    desacoplado = next(p for p in precios if p.periodo == 40)

    assert desacoplado.espana_eur_mwh == 100.27
    assert desacoplado.portugal_eur_mwh == 130.19


def test_cuando_el_mercado_esta_acoplado_los_dos_precios_coinciden():
    precios = leer_marginal(FICHERO)

    assert precios[0].espana_eur_mwh == precios[0].portugal_eur_mwh == 184.02


def test_ignora_la_cabecera_y_el_cierre():
    """El fichero abre con MARGINALPDBC y cierra con un asterisco."""
    assert all(p.periodo > 0 for p in leer_marginal(FICHERO))


def test_un_periodo_se_traduce_a_su_hora():
    """El periodo 1 es de 00:00 a 00:15; el 40 empieza a las 09:45."""
    assert precio_de_periodo(1) == "00:00"
    assert precio_de_periodo(40) == "09:45"
    assert precio_de_periodo(96) == "23:45"


def test_la_media_diaria_es_de_espana():
    """Es el precio que entra en un modelo financiero español."""
    precios = leer_marginal(FICHERO)

    assert media_diaria(precios) == pytest.approx((184.02 + 127.13 + 100.27 + 166.99) / 4)


def test_un_fichero_vacio_no_da_una_media_falsa():
    """Devolver 0 sería peor que no devolver nada: entraría en el modelo como un precio."""
    assert media_diaria([]) is None
