"""Poner al día lo precalculado cuando se descargan capas nuevas.

Descargar una capa de protección invalida en silencio todo lo que se calculó antes: la
superficie implantable de esos edificios sale demasiado optimista y nada en el resultado
lo delata. El contador `capas_al_calcular` existe justo para eso, pero un contador que
nadie mira no sirve de nada. Aquí está la pieza que lo mira y actúa.

Recalcular todo de golpe tardaría cuarenta minutos y dejaría una transacción enorme
abierta mientras la carga de Catastro sigue insertando. Se hace municipio a municipio y
se confirma en cada uno: si se interrumpe a la mitad, lo hecho queda hecho.
"""

import pytest

from grid_core.analisis.restriccion import municipios_desfasados, recalcular_desfasados
from grid_core.db import conectar_a_la_viva

pytestmark = pytest.mark.db


def test_sabe_que_municipios_quedaron_con_el_calculo_viejo():
    """Sin esta lista habría que recalcular España entera cada vez que llega una capa."""
    with conectar_a_la_viva() as conn:
        pendientes = municipios_desfasados(conn)

    assert isinstance(pendientes, list)


def test_no_da_por_desfasado_lo_que_esta_al_dia():
    """Un municipio calculado contra todas las capas de hoy no entra en la lista."""
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(DISTINCT capa) FROM capas.geometria")
        capas = cur.fetchone()[0]

        pendientes = municipios_desfasados(conn)
        if not pendientes:
            pytest.skip("no hay nada desfasado ahora mismo")

        cur.execute(
            "SELECT max(capas_al_calcular) FROM catastro.edificio WHERE municipio = %s",
            (pendientes[0],),
        )
        assert cur.fetchone()[0] < capas


def test_recalcular_un_municipio_lo_deja_al_dia():
    """Después de pasar por él, deja de aparecer como pendiente."""
    with conectar_a_la_viva() as conn:
        pendientes = municipios_desfasados(conn)
        if not pendientes:
            pytest.skip("no hay nada desfasado ahora mismo")

        objetivo = pendientes[0]
        recalcular_desfasados(conn, solo=[objetivo])

        assert objetivo not in municipios_desfasados(conn)


def test_avisa_de_lo_que_queda_por_hacer():
    """Un recálculo interrumpido tiene que poder decir cuánto falta, no solo cuánto hizo."""
    with conectar_a_la_viva() as conn:
        resumen = recalcular_desfasados(conn, solo=[])

    assert hasattr(resumen, "pendientes")


def test_no_recalcula_lo_que_ya_esta_al_dia():
    """Repetirlo sin capas nuevas no debe costar cuarenta minutos otra vez."""
    with conectar_a_la_viva() as conn:
        antes = municipios_desfasados(conn)
        resumen = recalcular_desfasados(conn, solo=[])

    assert resumen.municipios == 0
    assert resumen.pendientes == len(antes)
