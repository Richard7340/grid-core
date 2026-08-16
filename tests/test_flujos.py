"""Las formas de cobrar y pagar de cada tecnología.

No existe "el ingreso de un proyecto". Una fotovoltaica puede vender a mercado, tener un
PPA y cobrar garantías de origen. Un BESS gana con el arbitraje, con la banda de
regulación secundaria y con restricciones técnicas, y a la vez PAGA peajes por la energía
que carga. Un electrolizador o un centro de datos son casi todo coste de compra.

Modelar esto como un único número por MWh es lo que hace que un modelo se parezca poco al
negocio. Aquí cada flujo se declara aparte, con su unidad y su base de cálculo, y el motor
los suma sabiendo cuáles son ingreso y cuáles coste.
"""

import pytest

from grid_core.finanzas.flujos import (
    CATALOGO_FLUJOS,
    Flujo,
    flujos_de,
    resultado_anual,
)


def test_cada_tecnologia_declara_como_puede_cobrar():
    for tecnologia in ("FV", "EOL", "BESS", "DC", "H2"):
        assert flujos_de(tecnologia), f"{tecnologia} no declara ningún flujo"


def test_el_almacenamiento_tiene_mas_de_una_fuente_de_ingreso():
    """Un BESS que solo hiciera arbitraje dejaría fuera la mitad de su negocio."""
    ingresos = [f for f in flujos_de("BESS") if f.es_ingreso]

    assert len(ingresos) >= 3


def test_el_almacenamiento_tambien_paga_por_cargar():
    """La energía que carga se compra y además paga peajes. Olvidarlo infla la TIR."""
    costes = [f for f in flujos_de("BESS") if not f.es_ingreso]

    assert any("carga" in f.concepto.lower() for f in costes)
    assert any("peaje" in f.concepto.lower() for f in costes)


def test_el_centro_de_datos_es_sobre_todo_coste_de_energia():
    costes = [f for f in flujos_de("DC") if not f.es_ingreso]

    assert costes


def test_cada_flujo_dice_si_tenemos_su_valor_o_no():
    """Los servicios de ajuste no los tenemos medidos. Declararlo evita que alguien crea
    que el motor los está calculando cuando en realidad valen cero."""
    sin_dato = [f for f in CATALOGO_FLUJOS if not f.tenemos_dato]

    assert sin_dato, "si todos tuvieran dato, no haría falta la marca"
    for flujo in sin_dato:
        assert flujo.como_conseguirlo, f"{flujo.concepto} no dice de dónde sacarlo"


def test_el_resultado_suma_ingresos_y_resta_costes():
    flujos = [
        Flujo("FV", "venta a mercado", "EUR/MWh", es_ingreso=True, tenemos_dato=True),
        Flujo("FV", "peajes de generación", "EUR/MWh", es_ingreso=False, tenemos_dato=True),
    ]
    valores = {"venta a mercado": 50.0, "peajes de generación": 1.5}

    assert resultado_anual(flujos, valores, energia_mwh=1000) == pytest.approx(48_500.0)


def test_un_flujo_sin_valor_no_se_cuenta_como_cero_en_silencio():
    """Contar como cero un ingreso que no sabemos vale es subestimar; contar como cero un
    coste es inflar la TIR. En ambos casos hay que avisar."""
    flujos = [Flujo("BESS", "banda de secundaria", "EUR/MW/anio", es_ingreso=True, tenemos_dato=False)]

    with pytest.raises(ValueError, match="sin valor"):
        resultado_anual(flujos, valores={}, energia_mwh=1000)


def test_se_puede_calcular_solo_con_lo_que_se_tiene_si_se_pide_expresamente():
    """Para explorar vale, pero el resultado queda marcado como incompleto."""
    flujos = [
        Flujo("BESS", "arbitraje", "EUR/MWh", es_ingreso=True, tenemos_dato=True),
        Flujo("BESS", "banda de secundaria", "EUR/MW/anio", es_ingreso=True, tenemos_dato=False),
    ]

    total = resultado_anual(flujos, {"arbitraje": 40.0}, energia_mwh=1000, solo_disponibles=True)

    assert total == pytest.approx(40_000.0)
