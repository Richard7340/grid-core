"""Cuando la ambigüedad no importa porque el valor es el mismo.

En i-DE hay 860 posiciones con varias filas al mismo nivel de tensión. En 656 de ellas
todas traen exactamente la misma capacidad, así que emparejar en un orden u otro da el
mismo resultado: la ambigüedad es irrelevante y abstenerse sería perder 1.400
subestaciones sin ganar nada. En las otras 204 los valores difieren (ST BENIDORM trae
18,93 / 23,21 / 22,25) y ahí sí hay que abstenerse.
"""

import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.ingesta.reconciliacion import reconciliar_en_cascada
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_subestaciones


def _sub(id_, nombre, lat, lon, tension=66, dist="R1-001"):
    return Subestacion(id=id_, distribuidora=dist, nombre=nombre,
                       tension_kv=tension, lat=lat, lon=lon)


def _cap(id_, mw):
    return Capacidad(entidad_id=id_, entidad_tipo="rdd", periodo="2026-07",
                     servicio="gen", disponible_mw=mw)


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    # dos posiciones distintas en el MISMO punto y tensión: indistinguibles entre sí
    guardar_subestaciones(conn, [
        _sub("BASE_A", "ST CALPE", 38.6440, 0.0540),
        _sub("BASE_B", "ST CALPE", 38.6440, 0.0540),
    ])
    return conn


@pytest.mark.db
def test_empareja_el_grupo_cuando_todos_traen_el_mismo_valor(bd):
    entrantes = [_sub("NUEVO_1", "ST CALPE", 38.6440, 0.0540),
                 _sub("NUEVO_2", "ST CALPE", 38.6440, 0.0540)]
    caps = [_cap("NUEVO_1", 27.9), _cap("NUEVO_2", 27.9)]

    r = reconciliar_en_cascada(bd, entrantes, caps)

    assert {s.id for s in r.subestaciones} == {"BASE_A", "BASE_B"}
    assert r.emparejadas == 2
    assert r.ambiguas == 0
    assert r.por_metodo["grupo"] == 2


@pytest.mark.db
def test_se_abstiene_cuando_los_valores_difieren(bd):
    """ST BENIDORM real: 18,93 / 23,21 / 22,25. Ahí asignar al azar sería inventar."""
    entrantes = [_sub("NUEVO_1", "ST CALPE", 38.6440, 0.0540),
                 _sub("NUEVO_2", "ST CALPE", 38.6440, 0.0540)]
    caps = [_cap("NUEVO_1", 27.91), _cap("NUEVO_2", 27.97)]

    r = reconciliar_en_cascada(bd, entrantes, caps)

    assert {s.id for s in r.subestaciones} == {"NUEVO_1", "NUEVO_2"}
    assert r.ambiguas == 2


@pytest.mark.db
def test_tampoco_empareja_si_el_grupo_no_cuadra_en_tamano(bd):
    """Tres entrantes contra dos de la base: falta información para decidir."""
    entrantes = [_sub(f"NUEVO_{i}", "ST CALPE", 38.6440, 0.0540) for i in (1, 2, 3)]
    caps = [_cap(f"NUEVO_{i}", 27.9) for i in (1, 2, 3)]

    r = reconciliar_en_cascada(bd, entrantes, caps)

    assert r.ambiguas == 3


@pytest.mark.db
def test_el_resultado_no_depende_del_orden_de_entrada(bd):
    """Si el valor es el mismo, da igual el orden: el resultado debe ser idéntico.

    OJO: `reconciliar_en_cascada` MUTA los objetos que recibe (les reescribe el id), así
    que cada llamada necesita instancias frescas. Reutilizarlas hace que la segunda vea
    los ids ya reescritos y no encuentre sus capacidades.
    """
    def lote(orden):
        subs = {n: _sub(n, "ST CALPE", 38.6440, 0.0540) for n in ("NUEVO_1", "NUEVO_2")}
        return [subs[n] for n in orden], [_cap("NUEVO_1", 27.9), _cap("NUEVO_2", 27.9)]

    a = reconciliar_en_cascada(bd, *lote(("NUEVO_1", "NUEVO_2")))
    b = reconciliar_en_cascada(bd, *lote(("NUEVO_2", "NUEVO_1")))

    assert sorted(s.id for s in a.subestaciones) == sorted(s.id for s in b.subestaciones)
    assert a.por_metodo["grupo"] == b.por_metodo["grupo"] == 2
