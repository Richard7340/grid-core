import pytest

from grid_core.analisis.validacion_cruzada import Contraste, contrastar, datar_cnmc
from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_subestaciones


def _fila_cnmc(subestacion: str, tension: float, disponible: float) -> dict:
    return {
        "GESTOR_RED": "R1-299",
        "SUBESTACION": subestacion,
        "NIVEL_TENSION": tension,
        "CAP_DISPONIBLE": disponible,
    }


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_58038225_66", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULC", tension_kv=66),
        Subestacion(id="R1299_99999_20", distribuidora="R1-299", codigo="99999",
                    nombre="ALBOX", tension_kv=20),
    ])
    guardar_capacidad(conn, [
        Capacidad(entidad_id="R1299_58038225_66", entidad_tipo="rdd", periodo="2026-07",
                  servicio="gen", disponible_mw=5.0),
        Capacidad(entidad_id="R1299_99999_20", entidad_tipo="rdd", periodo="2026-07",
                  servicio="gen", disponible_mw=10.0),
        Capacidad(entidad_id="R1299_58038225_66", entidad_tipo="rdd", periodo="2026-06",
                  servicio="gen", disponible_mw=99.0),
        Capacidad(entidad_id="R1299_99999_20", entidad_tipo="rdd", periodo="2026-06",
                  servicio="gen", disponible_mw=99.0),
    ])
    return conn


@pytest.mark.db
def test_acuerdo_total_cuando_todos_los_valores_coinciden(bd):
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("ALBOX", 20, 10.0)]

    resultado = contrastar(bd, filas, "R1-299", "2026-07")

    assert resultado.comparados == 2
    assert resultado.coinciden == 2
    assert resultado.discrepan == 0
    assert resultado.acuerdo == 100.0


@pytest.mark.db
def test_acuerdo_parcial_cuando_algun_valor_no_cuadra(bd):
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("ALBOX", 20, 999.0)]

    resultado = contrastar(bd, filas, "R1-299", "2026-07")

    assert resultado.comparados == 2
    assert resultado.coinciden == 1
    assert resultado.discrepan == 1
    assert resultado.acuerdo == 50.0


@pytest.mark.db
def test_cuenta_lo_que_solo_esta_en_uno_de_los_dos(bd):
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("NUEVA", 132, 1.0)]

    resultado = contrastar(bd, filas, "R1-299", "2026-07")

    assert resultado.solo_cnmc == 1
    assert resultado.solo_nuestro == 1  # ALBOX no está en las filas de la CNMC


@pytest.mark.db
def test_datar_encuentra_el_periodo_con_mayor_acuerdo(bd):
    """Los valores de la muestra son los de julio: en junio todo vale 99 y no cuadra."""
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("ALBOX", 20, 10.0)]

    periodo, acuerdo = datar_cnmc(bd, filas, "R1-299")

    assert periodo == "2026-07"
    assert acuerdo == 100.0


@pytest.mark.db
def test_datar_devuelve_none_si_no_hay_nada_con_que_comparar(conn):
    aplicar_esquema(conn)

    periodo, acuerdo = datar_cnmc(conn, [_fila_cnmc("NADIE", 66, 5.0)], "R1-299")

    assert periodo is None
    assert acuerdo == 0.0


@pytest.fixture
def bd_grande(conn):
    """Diez subestaciones nuestras, para poder medir una cobertura pobre de verdad."""
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id=f"R1299_{i}_66", distribuidora="R1-299", codigo=str(i),
                    nombre=f"NUESTRA {i}", tension_kv=66)
        for i in range(10)
    ])
    guardar_capacidad(conn, [
        Capacidad(entidad_id=f"R1299_{i}_66", entidad_tipo="rdd", periodo="2026-07",
                  servicio="gen", disponible_mw=float(i))
        for i in range(10)
    ])
    return conn


@pytest.mark.db
def test_un_contraste_que_apenas_empareja_no_da_veredicto_de_acuerdo(bd_grande):
    """EL CASO i-DE, y la razón de existir de este arreglo.

    En la torre, i-DE emparejaba 2 filas de casi 3.000 y el contraste devolvía un 100%
    impecable, porque el porcentaje se calcula sobre lo comparado y no sabe nada de lo que
    se quedó fuera. Ese 100% se dio por bueno y llegó a papá como «cuadra con la CNMC».

    Un indicador que existe para detectar problemas no puede ser el que los tapa. Sin
    cobertura no hay veredicto, y el hueco se dice con números.
    """
    filas = [_fila_cnmc("NUESTRA 0", 66, 0.0)]
    filas += [_fila_cnmc(f"AJENA {i}", 66, float(i)) for i in range(9)]

    resultado = contrastar(bd_grande, filas, "R1-299", "2026-07")

    assert resultado.comparados == 1
    assert resultado.concluyente is False
    assert resultado.acuerdo is None
    assert "1" in resultado.veredicto and "10" in resultado.veredicto


@pytest.mark.db
def test_con_cobertura_suficiente_si_hay_veredicto(bd):
    """La otra mitad: el arreglo no puede volverse un «no lo sé» permanente."""
    filas = [_fila_cnmc("AGUADULC", 66, 5.0), _fila_cnmc("ALBOX", 20, 10.0)]

    resultado = contrastar(bd, filas, "R1-299", "2026-07")

    assert resultado.concluyente is True
    assert resultado.acuerdo == 100.0
    assert "100" in resultado.veredicto


@pytest.mark.db
def test_el_contraste_dice_cuantas_filas_tenia_cada_lado(bd_grande):
    """Sin los dos totales, «he comparado 2» no se puede leer: 2 de 2 es perfecto y 2 de
    3.000 es no haber mirado, y el número suelto es idéntico en los dos casos."""
    filas = [_fila_cnmc("NUESTRA 0", 66, 0.0), _fila_cnmc("AJENA", 66, 1.0)]

    resultado = contrastar(bd_grande, filas, "R1-299", "2026-07")

    assert resultado.nuestro_total == 10
    assert resultado.cnmc_total == 2


@pytest.mark.db
def test_la_cobertura_se_mide_contra_el_lado_mas_grande(bd_grande):
    """Medirla contra el lado pequeño la maquillaría: con 10 nuestras y 1 de la CNMC que
    empareja, dividir por 1 daría cobertura total y volveríamos al mismo engaño."""
    filas = [_fila_cnmc("NUESTRA 0", 66, 0.0)]

    resultado = contrastar(bd_grande, filas, "R1-299", "2026-07")

    assert resultado.cobertura == pytest.approx(0.1)
    assert resultado.concluyente is False


@pytest.mark.db
def test_datar_no_se_apoya_en_periodos_que_apenas_emparejan(bd_grande):
    """Datar es elegir el periodo con más acuerdo, y un periodo que empareja una fila de
    diez gana esa comparación con un 100% que no ha comprobado nada. Si ninguno concluye,
    lo correcto es no datar: inventar el mes de la CNMC arrastraría el error a la carga."""
    filas = [_fila_cnmc("NUESTRA 0", 66, 0.0)]

    periodo, acuerdo = datar_cnmc(bd_grande, filas, "R1-299")

    assert periodo is None
    assert acuerdo == 0.0


def test_las_cifras_reales_de_ide_en_la_torre_ya_no_se_leen_como_verificadas():
    """Las cifras son las medidas el 20-ago-2026 contra la base de producción: i-DE
    emparejaba 2 filas, 1.789 se quedaban solo en la nuestra y 2.010 solo en la CNMC. Con
    eso el contraste devolvía 100,00% y así llegó a papá como «cuadra con la CNMC».

    No hace falta base: se construye el resultado con los números tal cual salieron, para
    que este caso no pueda volver sin que un test se entere.
    """
    real = Contraste(gestor="R1-001", periodo="2026-07", comparados=2, coinciden=2,
                     discrepan=0, solo_nuestro=1789, solo_cnmc=2010)

    assert real.acuerdo is None
    assert real.concluyente is False
    assert real.cobertura < 0.001
    assert "NO CONCLUYENTE" in real.veredicto
    assert "2 filas emparejadas" in real.veredicto
