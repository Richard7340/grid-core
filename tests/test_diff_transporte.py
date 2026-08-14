import pytest

from grid_core.analisis.diff import comparar_transporte
from grid_core.dominio import CapacidadRdt, NudoRdt, ZonaRdt
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad_rdt, guardar_nudos, guardar_zonas


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_nudos(conn, [
        NudoRdt(id="ABRE 400", nombre="ABRE 400", ccaa="Aragón", tension_kv=400),
        NudoRdt(id="CIERRA 220", nombre="CIERRA 220", ccaa="Galicia", tension_kv=220),
    ])
    guardar_capacidad_rdt(conn, [
        CapacidadRdt(nudo_id="ABRE 400", periodo="2026-07", servicio="generacion",
                     margen_mpe_mw=100.0, margen_mges_mw=200.0),
        CapacidadRdt(nudo_id="CIERRA 220", periodo="2026-07", servicio="generacion",
                     margen_mpe_mw=500.0, margen_mges_mw=500.0),
    ])
    guardar_capacidad_rdt(conn, [
        CapacidadRdt(nudo_id="ABRE 400", periodo="2026-08", servicio="generacion",
                     margen_mpe_mw=350.0, margen_mges_mw=400.0),
        CapacidadRdt(nudo_id="CIERRA 220", periodo="2026-08", servicio="generacion",
                     margen_mpe_mw=120.0, margen_mges_mw=120.0),
    ])
    return conn


@pytest.mark.db
def test_detecta_aperturas_en_transporte(bd):
    cambios = comparar_transporte(bd, "2026-07", "2026-08")
    abre = [c for c in cambios if c.tipo == "abre"]

    assert [c.entidad_id for c in abre] == ["ABRE 400"]
    assert abre[0].variacion_mw == 250.0
    assert abre[0].red == "transporte"


@pytest.mark.db
def test_detecta_cierres_en_transporte(bd):
    cambios = comparar_transporte(bd, "2026-07", "2026-08")
    cierra = [c for c in cambios if c.tipo == "cierra"]

    assert cierra[0].entidad_id == "CIERRA 220"
    assert cierra[0].variacion_mw == -380.0


@pytest.mark.db
def test_usa_la_capacidad_efectiva_no_la_nodal(bd):
    """Si la zona limita, el radar debe contar lo que de verdad se puede pedir."""
    guardar_zonas(bd, [ZonaRdt(id="Z1", periodo="2026-08", criterio="Estático",
                               margen_mw=150.0, nudos=["ABRE 400"])])

    cambios = comparar_transporte(bd, "2026-07", "2026-08")
    abre = [c for c in cambios if c.entidad_id == "ABRE 400"][0]

    assert abre.ahora == 150.0, "la bolsa limita a 150, no los 350 del nudo"
    assert abre.variacion_mw == 50.0


@pytest.mark.db
def test_se_puede_pedir_el_servicio_de_almacenamiento(bd):
    guardar_capacidad_rdt(bd, [
        CapacidadRdt(nudo_id="ABRE 400", periodo="2026-07", servicio="almacenamiento",
                     margen_mpe_mw=10.0),
        CapacidadRdt(nudo_id="ABRE 400", periodo="2026-08", servicio="almacenamiento",
                     margen_mpe_mw=90.0),
    ])

    cambios = comparar_transporte(bd, "2026-07", "2026-08", servicio="almacenamiento")

    assert any(c.entidad_id == "ABRE 400" and c.variacion_mw == 80.0 for c in cambios)


@pytest.mark.db
def test_trae_la_comunidad_para_situarlo(bd):
    cambios = comparar_transporte(bd, "2026-07", "2026-08")

    assert all(c.ccaa for c in cambios)
