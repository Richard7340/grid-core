"""De cubierta a superficie realmente implantable: restar lo que está protegido.

Tener la huella de un edificio no basta. Lo que decide si ahí se puede poner algo es la
huella MENOS lo que caiga dentro de una figura de protección. Ese resto es el dato que el
motor necesita para discriminar.

Y hay una condición que gobierna todo este módulo: **el resultado vale lo que valgan las
capas cargadas**. Hoy hay una sola descargada de las 10.097 catalogadas, así que decir
«implantable» a secas sería una promesa que el sistema no puede sostener. Cada respuesta
lleva contra qué se ha cruzado y cuánto falta por cruzar.
"""

import pytest

from grid_core.analisis.implantable import (
    capas_disponibles_para_cruce, superficie_implantable,
)

pytestmark = pytest.mark.db

# Agres, cargado por el ingestor. Municipio real para que el test se rompa si algo cambia.
AGRES = "03003"


def test_calcula_la_superficie_bruta_de_un_uso():
    r = superficie_implantable(municipio=AGRES, uso="3_industrial")

    assert r.bruta_m2 > 0


def test_la_neta_nunca_supera_la_bruta():
    """Restar no puede sumar. Si pasara, el cruce estaría contando algo dos veces."""
    r = superficie_implantable(municipio=AGRES, uso="3_industrial")

    assert r.neta_m2 <= r.bruta_m2


def test_dice_contra_cuantas_capas_se_ha_cruzado(auditoria):
    """Sin esto, «implantable» es una palabra sin respaldo."""
    r = superficie_implantable(municipio=AGRES, uso="3_industrial")

    assert r.capas_cruzadas >= 1


def test_dice_cuantas_capas_del_catalogo_siguen_sin_descargar(auditoria):
    """Es la diferencia entre lo que se ha mirado y lo que se podría mirar."""
    r = superficie_implantable(municipio=AGRES, uso="3_industrial")

    assert r.capas_catalogadas > r.capas_cruzadas


def test_el_aviso_advierte_de_la_cobertura_parcial():
    """Un promotor tiene que saber que ese «implantable» es provisional."""
    r = superficie_implantable(municipio=AGRES, uso="3_industrial")

    assert "no se ha" in r.aviso.lower() or "parcial" in r.aviso.lower()


def test_un_municipio_sin_edificios_devuelve_cero_sin_reventar():
    """No tener datos de un municipio no es un error: es que no se ha cargado."""
    r = superficie_implantable(municipio="99999", uso="3_industrial")

    assert r.bruta_m2 == 0
    assert r.neta_m2 == 0


def test_se_puede_preguntar_por_cualquier_uso():
    residencial = superficie_implantable(municipio=AGRES, uso="1_residential")

    assert residencial.bruta_m2 > 0


def test_se_pueden_listar_las_capas_disponibles_para_cruzar(auditoria):
    """Quien configura el motor tiene que saber qué restricciones se van a aplicar."""
    capas = capas_disponibles_para_cruce()

    assert capas
    assert all("nombre" in c and "geometrias" in c for c in capas)


def test_el_recuento_de_edificios_acompana_a_la_superficie():
    """Cien metros repartidos en veinte naves no es lo mismo que en una."""
    r = superficie_implantable(municipio=AGRES, uso="3_industrial")

    assert r.edificios > 0
