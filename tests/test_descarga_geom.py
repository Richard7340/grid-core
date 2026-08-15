"""La rejilla con la que se trae una capa oficial a casa.

Pedir España entera de una vez son cientos de megas en una respuesta, y hay servidores
que la cortan a medias sin avisar. Por recuadros, cada trozo es manejable y un fallo se
ve: si una celda falla, esa zona NO se descargó y no puede darse por cribada.
"""

from grid_core.capas.descarga_geom import RECUADROS_ESPANA, ResumenDescarga, rejilla


def test_parte_un_recuadro_en_celdas():
    celdas = rejilla((0.0, 0.0, 2.0, 2.0), paso=1.0)

    assert len(celdas) == 4
    assert (0.0, 0.0, 1.0, 1.0) in celdas


def test_la_ultima_celda_no_se_sale_del_recuadro():
    """Con pasos que no dividen exacto, el borde se recorta en vez de desbordarse."""
    celdas = rejilla((0.0, 0.0, 2.5, 1.0), paso=1.0)

    assert max(c[2] for c in celdas) == 2.5


def test_la_rejilla_cubre_espana_y_canarias():
    assert len(RECUADROS_ESPANA) == 2
    peninsula, canarias = RECUADROS_ESPANA
    assert peninsula[0] < -9.0 and peninsula[2] > 4.0   # de Galicia a Menorca
    assert canarias[0] < -18.0 and canarias[3] < 30.0


def test_una_descarga_sin_incidencias_esta_completa():
    assert ResumenDescarga(capa="x", elementos=100, guardados=100).completa is True


def test_si_falla_una_celda_la_capa_no_esta_completa():
    """Una zona que no se descargó no puede darse por cribada."""
    resumen = ResumenDescarga(capa="x", incidencias=["(-6,38,-4,40): timeout"])

    assert resumen.completa is False
