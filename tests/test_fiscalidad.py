"""Los impuestos que gravan un proyecto, y dónde cae cada uno en el flujo de caja.

Un tributo mal colocado en el modelo hace más daño que uno olvidado. El ICIO se paga UNA
VEZ, al pedir la licencia; el canon eólico se paga TODOS LOS AÑOS por cada aerogenerador,
llueva o no; y el IVPEE muerde el ingreso, así que crece con la producción. Meterlos todos
como "un porcentaje de algo" da una TIR que no se parece a la realidad.

Por eso la pieza central de este módulo no es el tipo impositivo sino la BASE: sobre qué
se calcula y con qué periodicidad. Eso es lo que decide si un tributo entra en el CAPEX,
en el OPEX fijo o en el OPEX variable.

Y un cuidado que viene de haberlo visto: hay tributos que se citan como vigentes y no lo
están, sea porque fueron suspendidos por decreto-ley o porque los anuló un tribunal.
Guardarlos marcados evita que acaben en un modelo por inercia.
"""

import pytest

from grid_core.finanzas.fiscalidad import Tributo, coste_fiscal


# ---------------------------------------------------------------------------
# Tributos reales, con su base verificada
# ---------------------------------------------------------------------------

# Extremadura, LOTUS art. 70.2: canon por calificación rústica, sobre la INVERSIÓN.
CANON_EXTREMADURA = Tributo(
    nombre="canon_calificacion_rustica",
    ambito="autonomico",
    base="inversion",
    tipo_pct=2.0,
    periodicidad="unica",
    norma="Ley 11/2018 (LOTUS)",
    articulo="art. 70.2",
    comunidad="Extremadura",
)

# ICIO: se paga una vez, al pedir la licencia. Techo legal del 4%.
ICIO = Tributo(
    nombre="icio",
    ambito="local",
    base="ejecucion_material",
    tipo_pct=4.0,
    periodicidad="unica",
    norma="TRLRHL",
    articulo="arts. 100 a 103",
)

# Galicia: por aerogenerador y año, con independencia de lo que produzca.
CANON_EOLICO_GALICIA = Tributo(
    nombre="canon_eolico",
    ambito="autonomico",
    base="por_elemento",
    importe_por_elemento_eur=5900.0,
    periodicidad="anual",
    norma="Ley 8/2009",
    articulo="arts. 12 a 16",
    comunidad="Galicia",
    aplica_a=("EOL",),
)


# ---------------------------------------------------------------------------
# Cada base cae en un sitio distinto del flujo
# ---------------------------------------------------------------------------

def test_un_tributo_sobre_la_inversion_se_paga_una_vez_y_va_al_capex():
    c = coste_fiscal([CANON_EXTREMADURA], inversion_eur=10_000_000)

    assert c.unico_eur == 200_000
    assert c.anual_eur == 0
    assert c.donde_va["canon_calificacion_rustica"] == "capex"


def test_un_tributo_por_elemento_se_paga_todos_los_anos_y_va_al_opex_fijo():
    """Un parque de 10 aerogeneradores paga aunque no sople el viento."""
    c = coste_fiscal([CANON_EOLICO_GALICIA], elementos=10, tecnologia="EOL")

    assert c.anual_eur == 59_000
    assert c.donde_va["canon_eolico"] == "opex_fijo"


def test_un_tributo_sobre_ingresos_escala_con_la_produccion_y_va_al_opex_variable():
    ivpee = Tributo(
        nombre="ivpee", ambito="estatal", base="ingresos", tipo_pct=7.0,
        periodicidad="anual", norma="Ley 15/2012", articulo="art. 6",
    )
    c = coste_fiscal([ivpee], ingresos_anuales_eur=3_000_000)

    assert c.anual_eur == 210_000
    assert c.donde_va["ivpee"] == "opex_variable"


def test_los_tributos_se_acumulan_por_donde_caen_y_no_en_un_solo_saco():
    """Sumar un pago único con uno anual daría una cifra que no significa nada."""
    c = coste_fiscal(
        [CANON_EXTREMADURA, ICIO, CANON_EOLICO_GALICIA],
        inversion_eur=10_000_000, ejecucion_material_eur=8_000_000,
        elementos=10, tecnologia="EOL",
    )

    assert c.unico_eur == 200_000 + 320_000
    assert c.anual_eur == 59_000


# ---------------------------------------------------------------------------
# La tecnología filtra
# ---------------------------------------------------------------------------

def test_un_tributo_de_una_tecnologia_no_alcanza_a_las_demas():
    """El canon eólico no lo paga una fotovoltaica por muchos paneles que tenga."""
    c = coste_fiscal([CANON_EOLICO_GALICIA], elementos=10, tecnologia="FV")

    assert c.anual_eur == 0


def test_un_tributo_sin_tecnologia_alcanza_a_todas():
    for tecnologia in ("FV", "EOL", "BESS"):
        c = coste_fiscal([ICIO], ejecucion_material_eur=8_000_000, tecnologia=tecnologia)

        assert c.unico_eur == 320_000


# ---------------------------------------------------------------------------
# Lo que no está vigente no suma, pero se conserva
# ---------------------------------------------------------------------------

def test_un_tributo_suspendido_no_suma_pero_sigue_apareciendo():
    """Las suspensiones del IVPEE han ido y venido: hay que poder reactivarlo sin buscarlo."""
    suspendido = Tributo(
        nombre="ivpee", ambito="estatal", base="ingresos", tipo_pct=7.0,
        periodicidad="anual", norma="Ley 15/2012", articulo="art. 6",
        estado="suspendido", motivo_estado="suspendido por decreto-ley",
    )
    c = coste_fiscal([suspendido], ingresos_anuales_eur=3_000_000)

    assert c.anual_eur == 0
    assert "ivpee" in c.no_aplicados


def test_un_tributo_anulado_por_un_tribunal_tampoco_suma():
    anulado = Tributo(
        nombre="impuesto_x", ambito="autonomico", base="inversion", tipo_pct=3.0,
        periodicidad="unica", norma="Ley autonómica X", articulo="art. 1",
        estado="anulado", motivo_estado="anulado por sentencia",
    )
    c = coste_fiscal([anulado], inversion_eur=10_000_000)

    assert c.unico_eur == 0


def test_un_tributo_no_vigente_exige_decir_por_que():
    """Guardar uno anulado sin decir quién lo tumbó invita a volver a usarlo."""
    with pytest.raises(ValueError, match="motivo"):
        Tributo(
            nombre="x", ambito="estatal", base="ingresos", tipo_pct=7.0,
            periodicidad="anual", norma="N", articulo="art. 1", estado="anulado",
        )


# ---------------------------------------------------------------------------
# Todo lleva su fundamento y su aviso
# ---------------------------------------------------------------------------

def test_un_tributo_sin_norma_no_se_admite():
    with pytest.raises(ValueError, match="norma"):
        Tributo(
            nombre="x", ambito="local", base="inversion", tipo_pct=4.0,
            periodicidad="unica", norma="", articulo="",
        )


def test_el_resultado_dice_que_tributos_entraron_en_cada_cifra():
    c = coste_fiscal([ICIO], ejecucion_material_eur=8_000_000)

    assert "icio" in c.aplicados


def test_avisa_cuando_falta_la_base_para_calcular_un_tributo():
    """Sin conocer la inversión no se puede calcular el canon: se dice, no se pone cero."""
    c = coste_fiscal([CANON_EXTREMADURA])

    assert "canon_calificacion_rustica" in c.sin_calcular
    assert c.unico_eur == 0
