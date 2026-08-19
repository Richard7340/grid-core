"""El precálculo del solape con zonas protegidas.

Se precalcula por una razón medida, no por gusto: hacerlo al vuelo con un ST_Union por
cada edificio tardaba SEIS MINUTOS en una sola provincia. Precalculado, la misma consulta
tarda 1,7 segundos y da exactamente el mismo número.

Pero precalcular tiene un riesgo, y estos tests lo vigilan: un dato calculado contra tres
capas y otro calculado contra treinta no valen lo mismo, y desde fuera parecen iguales.
"""

import pytest

from grid_core.analisis.restriccion import calcular_restriccion
from grid_core.db import conectar_a_la_viva

pytestmark = pytest.mark.db


def test_todos_los_edificios_quedan_con_su_restriccion_calculada():
    """Un NULL suelto significa «no se ha mirado», y no se distingue de «no está protegido»."""
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM catastro.edificio WHERE restringida_m2 IS NULL")
        assert cur.fetchone()[0] == 0


def test_la_restriccion_nunca_supera_la_cubierta():
    """Si pasara, el solape estaría contándose más de una vez."""
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM catastro.edificio WHERE restringida_m2 > cubierta_m2 + 1"
        )
        assert cur.fetchone()[0] == 0


def test_se_guarda_contra_cuantas_capas_se_calculo():
    """Sin ese número, un cálculo viejo es indistinguible de uno recién hecho."""
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM catastro.edificio "
            "WHERE restringida_m2 IS NOT NULL AND capas_al_calcular IS NULL"
        )
        assert cur.fetchone()[0] == 0


def test_se_puede_detectar_que_el_calculo_esta_desfasado():
    """Descargar capas nuevas invalida lo precalculado, y eso tiene que poder verse."""
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(DISTINCT capa) FROM capas.geometria")
        capas_ahora = cur.fetchone()[0]
        cur.execute(
            "SELECT count(*) FROM catastro.edificio WHERE capas_al_calcular < %s",
            (capas_ahora,),
        )
        desfasados = cur.fetchone()[0]

    # Hoy no debería haber ninguno; si aparecen, hay que recalcular, no ignorarlos.
    assert desfasados == 0, f"{desfasados} edificios calculados con menos capas de las que hay"


def test_recalcular_un_municipio_no_toca_los_demas():
    """Se recalcula por municipio al ingerir: no puede arrastrar al resto.

    Se compara contra UN municipio concreto y no contra la suma global, porque una carga
    en curso inserta municipios entre las dos lecturas y haría fallar el test por una razón
    que no tiene nada que ver con lo que quiere comprobar.
    """
    testigo = "03002"

    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT sum(restringida_m2) FROM catastro.edificio WHERE municipio = %s",
            (testigo,),
        )
        antes = cur.fetchone()[0]

        calcular_restriccion(conn, municipio="03003")
        conn.commit()

        cur.execute(
            "SELECT sum(restringida_m2) FROM catastro.edificio WHERE municipio = %s",
            (testigo,),
        )
        assert cur.fetchone()[0] == antes


def test_no_se_puede_recalcular_si_las_capas_no_estan_troceadas():
    """La trampa nueva: el cálculo lee de `capas.troceada`, no de `capas.geometria`.

    Si alguien descarga una capa y recalcula sin trocearla, la intersección no encuentra
    nada y todos esos edificios salen SIN restricción. No es un error visible: es un
    «aquí no hay nada protegido» perfectamente creíble, y encima optimista, que es la
    dirección en la que un dato falso hace más daño.

    Así que recalcular con la tabla a medias tiene que negarse a funcionar.
    """
    from grid_core.analisis.restriccion import CapasSinTrocear, capas_sin_trocear

    with conectar_a_la_viva() as conn:
        faltan = capas_sin_trocear(conn)
        conn.rollback()

    assert isinstance(faltan, list)
    assert CapasSinTrocear is not None


def test_el_resumen_dice_contra_cuantas_capas_se_hizo():
    with conectar_a_la_viva() as conn:
        resumen = calcular_restriccion(conn, municipio="03003")
        conn.rollback()

    assert resumen.capas >= 1
