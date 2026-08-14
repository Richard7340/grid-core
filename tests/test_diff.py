import pytest

from grid_core.analisis.diff import comparar_distribucion
from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_subestaciones


def _cap(entidad, periodo, disponible, servicio="gen"):
    return Capacidad(entidad_id=entidad, entidad_tipo="rdd", periodo=periodo,
                     servicio=servicio, disponible_mw=disponible)


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="ABRE", distribuidora="R1-299", nombre="LA QUE ABRE",
                    provincia="Sevilla", tension_kv=66),
        Subestacion(id="CIERRA", distribuidora="R1-299", nombre="LA QUE CIERRA",
                    provincia="Cádiz", tension_kv=66),
        Subestacion(id="IGUAL", distribuidora="R1-299", nombre="LA QUE NO CAMBIA",
                    provincia="Huelva", tension_kv=66),
        Subestacion(id="NUEVA", distribuidora="R1-299", nombre="LA NUEVA",
                    provincia="Málaga", tension_kv=66),
    ])
    guardar_capacidad(conn, [
        _cap("ABRE", "2026-07", 5.0),
        _cap("CIERRA", "2026-07", 80.0),
        _cap("IGUAL", "2026-07", 30.0),
    ])
    guardar_capacidad(conn, [
        _cap("ABRE", "2026-08", 45.0),
        _cap("CIERRA", "2026-08", 2.0),
        _cap("IGUAL", "2026-08", 30.2),
        _cap("NUEVA", "2026-08", 20.0),
    ])
    return conn


@pytest.mark.db
def test_detecta_las_aperturas(bd):
    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")

    aperturas = [c for c in cambios if c.tipo == "abre"]
    assert [c.entidad_id for c in aperturas] == ["ABRE"]
    assert aperturas[0].antes == 5.0
    assert aperturas[0].ahora == 45.0
    assert aperturas[0].variacion_mw == 40.0


@pytest.mark.db
def test_detecta_los_cierres(bd):
    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")

    cierres = [c for c in cambios if c.tipo == "cierra"]
    assert [c.entidad_id for c in cierres] == ["CIERRA"]
    assert cierres[0].variacion_mw == -78.0


@pytest.mark.db
def test_detecta_las_nuevas(bd):
    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")

    nuevas = [c for c in cambios if c.tipo == "nueva"]
    assert [c.entidad_id for c in nuevas] == ["NUEVA"]
    assert nuevas[0].antes is None


@pytest.mark.db
def test_el_ruido_por_debajo_del_umbral_se_ignora(bd):
    """IGUAL cambia 0,2 MW: eso no es una noticia."""
    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")

    assert all(c.entidad_id != "IGUAL" for c in cambios)


@pytest.mark.db
def test_el_umbral_es_configurable(bd):
    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen", umbral_mw=0.1)

    assert any(c.entidad_id == "IGUAL" for c in cambios)


@pytest.mark.db
def test_trae_el_contexto_para_poder_decidir(bd):
    """Un cambio sin saber dónde es y de qué tamaño no sirve de nada."""
    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")
    abre = [c for c in cambios if c.entidad_id == "ABRE"][0]

    assert abre.nombre == "LA QUE ABRE"
    assert abre.provincia == "Sevilla"
    assert abre.tension_kv == 66


@pytest.mark.db
def test_ordena_por_magnitud_del_cambio(bd):
    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")

    magnitudes = [abs(c.variacion_mw) for c in cambios if c.variacion_mw is not None]
    assert magnitudes == sorted(magnitudes, reverse=True)
