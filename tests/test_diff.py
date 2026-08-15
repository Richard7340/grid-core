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


@pytest.mark.db
def test_no_inventa_altas_cuando_la_fuente_no_publico_ese_mes(bd):
    """El caso real que casi arruina el radar.

    UFD no publicó julio de 2026. Al comparar julio con agosto, TODA su red aparecía
    como 'nueva': 139 falsas alarmas. Si una distribuidora no tiene ni un dato en el
    periodo anterior, sus entidades no son altas: es que no hay con qué comparar.
    """
    guardar_subestaciones(bd, [
        Subestacion(id="OTRA_DIST", distribuidora="R1-002", nombre="DE OTRA",
                    provincia="Lugo", tension_kv=66),
    ])
    # R1-002 solo tiene dato en agosto: no publicó julio
    guardar_capacidad(bd, [_cap("OTRA_DIST", "2026-08", 50.0)])

    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")

    assert all(c.entidad_id != "OTRA_DIST" for c in cambios), (
        "sin dato previo de esa distribuidora no se puede decir que sea un alta"
    )
    # pero la que SÍ es nueva de una distribuidora que sí publicó, sigue saliendo
    assert any(c.entidad_id == "NUEVA" for c in cambios)


@pytest.mark.db
def test_informa_de_las_fuentes_sin_comparacion(bd):
    """No basta con callarlas: hay que decir que ese mes no se pudo comparar."""
    from grid_core.analisis.diff import fuentes_sin_comparacion

    guardar_subestaciones(bd, [
        Subestacion(id="OTRA_DIST", distribuidora="R1-002", nombre="DE OTRA"),
    ])
    guardar_capacidad(bd, [_cap("OTRA_DIST", "2026-08", 50.0)])

    faltan = fuentes_sin_comparacion(bd, "2026-07", "2026-08", servicio="gen")

    assert "R1-002" in faltan
    assert "R1-299" not in faltan


@pytest.mark.db
def test_no_anuncia_desapariciones_cuando_la_fuente_no_publico_el_mes_nuevo(bd):
    """El espejo del caso de UFD, y más grave.

    i-DE tiene julio (rellenado desde la CNMC) pero no agosto, porque su web lleva doce
    días caída. Sin esto, el boletín anunciaba que habían DESAPARECIDO 327 subestaciones,
    cuando lo único que pasa es que su web no responde.
    """
    guardar_subestaciones(bd, [
        Subestacion(id="DE_CAIDA", distribuidora="R1-001", nombre="LA DE LA WEB CAÍDA",
                    provincia="Valencia", tension_kv=66),
    ])
    guardar_capacidad(bd, [_cap("DE_CAIDA", "2026-07", 40.0)])

    cambios = comparar_distribucion(bd, "2026-07", "2026-08", servicio="gen")

    assert all(c.entidad_id != "DE_CAIDA" for c in cambios), (
        "sin dato nuevo de esa distribuidora no se puede decir que haya desaparecido"
    )
    # las de la distribuidora que sí publicó los dos meses siguen saliendo
    assert any(c.entidad_id == "ABRE" for c in cambios)


@pytest.mark.db
def test_informa_de_las_fuentes_que_faltan_en_cualquiera_de_los_dos_meses(bd):
    from grid_core.analisis.diff import fuentes_sin_comparacion

    guardar_subestaciones(bd, [
        Subestacion(id="DE_CAIDA", distribuidora="R1-001", nombre="X"),
    ])
    guardar_capacidad(bd, [_cap("DE_CAIDA", "2026-07", 40.0)])

    faltan = fuentes_sin_comparacion(bd, "2026-07", "2026-08", servicio="gen")

    assert "R1-001" in faltan
