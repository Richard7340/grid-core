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
    importe_por_unidad_eur=5900.0,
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


# ---------------------------------------------------------------------------
# El IVPEE no es un porcentaje: es un calendario
# ---------------------------------------------------------------------------
#
# Art. 15 del RDL 18/2026 (convalidado el 23/07/2026), que reescribe el art. 8 de la Ley
# 15/2012: 3,5% en 2027 y 0% desde 2028 «con vigencia indefinida». Un modelo con 7%
# perpetuo INFRAVALORA la TIR de cualquier proyecto con puesta en marcha desde 2027.
#
# Y en 2026 ni siquiera es un tipo plano: el art. 14 del mismo decreto-ley minora la base
# por trimestres (10% / 100% / 30% / 40%), así que depende del perfil de INGRESO del año,
# no de la energía. Una planta con estacionalidad no paga lo mismo que una plana.

from grid_core.finanzas.fiscalidad import ivpee_del_ano, PESOS_TRIMESTRALES_2026


def test_el_tipo_del_ivpee_baja_segun_el_calendario_legal():
    assert ivpee_del_ano(2026).tipo_pct == 7.0
    assert ivpee_del_ano(2027).tipo_pct == 3.5
    assert ivpee_del_ano(2028).tipo_pct == 0.0


def test_desde_2028_el_tipo_se_mantiene_en_cero_indefinidamente():
    for ano in (2028, 2035, 2050):
        assert ivpee_del_ano(ano).tipo_pct == 0.0


def test_en_2026_la_base_va_minorada_por_trimestres():
    """El segundo trimestre está minorado al 100%: ese trimestre no paga nada."""
    assert PESOS_TRIMESTRALES_2026 == (0.90, 0.00, 0.70, 0.60)


def test_una_planta_con_estacionalidad_no_paga_lo_mismo_que_una_plana_en_2026():
    """El peso depende del INGRESO de cada trimestre, no de la energía ni del promedio."""
    plana = ivpee_del_ano(2026, ingresos_por_trimestre_eur=(250_000,) * 4)
    verano = ivpee_del_ano(2026, ingresos_por_trimestre_eur=(100_000, 400_000, 400_000, 100_000))

    assert plana.cuota_eur != verano.cuota_eur


def test_el_trimestre_exento_hace_que_concentrar_ingresos_ahi_pague_menos():
    concentrado_en_t2 = ivpee_del_ano(2026, ingresos_por_trimestre_eur=(0, 1_000_000, 0, 0))

    assert concentrado_en_t2.cuota_eur == 0


def test_a_partir_de_2027_ya_no_hay_ponderacion_trimestral():
    r = ivpee_del_ano(2027, ingresos_por_trimestre_eur=(250_000,) * 4)

    assert r.cuota_eur == 1_000_000 * 0.035


# ---------------------------------------------------------------------------
# La trampa RECORE: bajar el impuesto no siempre mejora la TIR
# ---------------------------------------------------------------------------

def test_en_recore_la_bajada_del_impuesto_no_se_traduce_en_mas_tir():
    """DA 5ª del RDL 18/2026: ordena reajustar los parámetros retributivos para
    neutralizar la rebaja. El ahorro se lo queda el sistema, no el promotor."""
    r = ivpee_del_ano(2027, ingresos_por_trimestre_eur=(250_000,) * 4, regimen="RECORE")

    assert r.ahorro_es_del_promotor is False
    assert "recore" in r.aviso.lower() or "retributiv" in r.aviso.lower()


def test_en_merchant_y_ppa_el_ahorro_si_es_del_promotor():
    for regimen in ("merchant", "PPA"):
        r = ivpee_del_ano(2027, ingresos_por_trimestre_eur=(250_000,) * 4, regimen=regimen)

        assert r.ahorro_es_del_promotor is True


def test_el_cero_de_2028_se_marca_como_reversible():
    """Es una redacción legal, no una ley de la naturaleza: una ley futura puede volver."""
    r = ivpee_del_ano(2030)

    assert "reversible" in r.aviso.lower() or "futura" in r.aviso.lower()


# ---------------------------------------------------------------------------
# La superficie como base: Aragón y La Rioja gravan la FV por hectárea
# ---------------------------------------------------------------------------

FV_ARAGON = Tributo(
    nombre="impuesto_fv_aragon",
    ambito="autonomico",
    base="superficie",
    importe_por_unidad_eur=1000.0,
    periodicidad="anual",
    norma="Decreto Legislativo 1/2025 de Aragón",
    articulo="art. 47.1",
    comunidad="Aragón",
    aplica_a=("FV",),
)


def test_un_tributo_por_hectarea_se_calcula_sobre_la_superficie_vallada():
    """Aragón: 1.000 €/ha para plantas de 60 a 100 ha. Es OPEX fijo, no variable."""
    c = coste_fiscal([FV_ARAGON], superficie_ha=100, tecnologia="FV")

    assert c.anual_eur == 100_000
    assert c.donde_va["impuesto_fv_aragon"] == "opex_fijo"


def test_sin_superficie_no_se_calcula_el_tributo_por_hectarea():
    c = coste_fiscal([FV_ARAGON], tecnologia="FV")

    assert "impuesto_fv_aragon" in c.sin_calcular


# ---------------------------------------------------------------------------
# Exenciones temporales: el escalón de Castilla y León
# ---------------------------------------------------------------------------
#
# Art. 53.2.b) del DLeg 1/2013: exentas «las instalaciones y demás elementos
# patrimoniales afectos durante los cinco primeros años naturales desde su puesta en
# funcionamiento a partir del 1 de enero de 2017». Casi nadie lo modela, y desplaza el
# coste fuera de la ventana donde más pesa el descuento.

EOLICO_CYL = Tributo(
    nombre="afeccion_medioambiental_cyl",
    ambito="autonomico",
    base="por_elemento",
    importe_por_unidad_eur=12_000.0,
    periodicidad="anual",
    norma="Decreto Legislativo 1/2013 de Castilla y León",
    articulo="arts. 54.3 y 55.3",
    comunidad="Castilla y León",
    aplica_a=("EOL",),
    anos_exentos_desde_puesta_en_marcha=5,
)


def test_castilla_y_leon_no_cobra_los_cinco_primeros_anos():
    c = coste_fiscal([EOLICO_CYL], elementos=20, tecnologia="EOL", ano_de_operacion=3)

    assert c.anual_eur == 0
    assert "afeccion_medioambiental_cyl" in c.exentos_por_ahora


def test_a_partir_del_sexto_ano_si_cobra():
    c = coste_fiscal([EOLICO_CYL], elementos=20, tecnologia="EOL", ano_de_operacion=6)

    assert c.anual_eur == 240_000


def test_sin_decir_el_ano_de_operacion_se_asume_el_regimen_pleno():
    """Prudencia: si no se sabe en qué año está, no se regala la exención."""
    c = coste_fiscal([EOLICO_CYL], elementos=20, tecnologia="EOL")

    assert c.anual_eur == 240_000


# ---------------------------------------------------------------------------
# Tributos con fecha: los que cambian o desaparecen
# ---------------------------------------------------------------------------

def test_un_tributo_que_aun_no_ha_entrado_en_vigor_no_suma():
    """El canon eólico gallego cambia de base el 01/01/2027: hasta entonces no aplica."""
    futuro = Tributo(
        nombre="canon_eolico_galicia_2027", ambito="autonomico", base="por_elemento",
        importe_por_unidad_eur=15_000.0, periodicidad="anual",
        norma="Ley 8/2009 (redacción Ley 5/2024)", articulo="art. 15.1",
        comunidad="Galicia", aplica_a=("EOL",), vigente_desde=2027,
    )
    c = coste_fiscal([futuro], elementos=20, tecnologia="EOL", ano=2026)

    assert c.anual_eur == 0


def test_ese_mismo_tributo_si_suma_cuando_llega_su_fecha():
    futuro = Tributo(
        nombre="canon_eolico_galicia_2027", ambito="autonomico", base="por_elemento",
        importe_por_unidad_eur=15_000.0, periodicidad="anual",
        norma="Ley 8/2009 (redacción Ley 5/2024)", articulo="art. 15.1",
        comunidad="Galicia", aplica_a=("EOL",), vigente_desde=2027,
    )
    c = coste_fiscal([futuro], elementos=20, tecnologia="EOL", ano=2027)

    assert c.anual_eur == 300_000


def test_un_tributo_que_se_suprime_deja_de_sumar_en_su_fecha():
    """La Comunitat Valenciana suprime el suyo para devengos desde el 01/01/2027."""
    caduca = Tributo(
        nombre="impuesto_cv", ambito="autonomico", base="por_elemento",
        importe_por_unidad_eur=700.0, periodicidad="anual",
        norma="Ley 10/2012", articulo="art. 1", comunidad="Comunidad Valenciana",
        vigente_hasta=2026,
    )
    assert coste_fiscal([caduca], elementos=10, ano=2026).anual_eur == 7_000
    assert coste_fiscal([caduca], elementos=10, ano=2027).anual_eur == 0


# ---------------------------------------------------------------------------
# El catálogo real
# ---------------------------------------------------------------------------

from grid_core.finanzas.fiscalidad import catalogo, tributos_de, no_aplicar


def test_todo_tributo_del_catalogo_dice_de_donde_sale():
    """El constructor ya lo exige; esto lo comprueba sobre el fichero entero."""
    assert tributos_de()


def test_un_tributo_autonomico_no_alcanza_a_otra_comunidad():
    """El canon eólico gallego no lo paga un parque manchego."""
    nombres = {t.nombre for t in tributos_de(comunidad="Castilla-La Mancha")}

    assert "canon_eolico_clm" in nombres
    assert "canon_eolico_galicia" not in nombres


def test_los_estatales_alcanzan_a_todas_las_comunidades():
    for comunidad in ("Galicia", "Aragón", "Extremadura"):
        nombres = {t.nombre for t in tributos_de(comunidad=comunidad)}

        assert "ivpee" in nombres


def test_el_catalogo_guarda_lo_que_NO_hay_que_aplicar_con_su_motivo():
    """Que un promotor vea por qué no le aplica vale tanto como el dato."""
    fantasmas = no_aplicar()

    assert any("1,5%" in f["nombre"] for f in fantasmas)
    for f in fantasmas:
        assert f["por_que"]


def test_se_guardan_las_comunidades_que_no_gravan_la_generacion():
    """Cataluña, Extremadura y Valencia NO gravan renovables: es información de negocio."""
    sin_tributo = {c["comunidad"] for c in catalogo()["sin_tributo_propio_sobre_generacion"]}

    assert "Cataluña" in sin_tributo
    assert "Extremadura" in sin_tributo


# ---------------------------------------------------------------------------
# El IBI: se sabe que aplica, no cuánto
# ---------------------------------------------------------------------------

def test_el_catalogo_dice_que_las_renovables_son_bienes_de_caracteristicas_especiales():
    ibi = catalogo()["ibi"]

    assert ibi["es_bice"] is True
    assert "BOE-B-2008-236091" in ibi["prueba"]


def test_el_ibi_no_lleva_cifra_porque_no_existe_modulo_oficial():
    """Verificado sobre el RD 1464/2007: cero apariciones de solar, eólico o fotovoltaico."""
    ibi = catalogo()["ibi"]

    assert "NO EXISTE" in ibi["por_que_no_hay_cifra"]
    assert ibi["como_cerrarlo"]


def test_los_canones_urbanisticos_cubren_las_comunidades_que_faltaban():
    comunidades = {c["comunidad"] for c in catalogo()["canones_urbanisticos"]}

    for c in ("Galicia", "Asturias", "Canarias", "Islas Baleares", "Madrid", "Navarra"):
        assert c in comunidades


def test_las_comunidades_sin_canon_se_guardan_con_su_hallazgo_negativo():
    """Saber que Galicia NO tiene canon vale tanto como saber el de Canarias."""
    sin_canon = [
        c for c in catalogo()["canones_urbanisticos"] if c["porcentaje"] == 0.0
    ]

    assert {"Galicia", "Navarra", "País Vasco"} <= {c["comunidad"] for c in sin_canon}
    for c in sin_canon:
        assert c["nota"]


# ---------------------------------------------------------------------------
# El mapa completo: 17 de 17
# ---------------------------------------------------------------------------

def test_las_diecisiete_comunidades_estan_comprobadas():
    """O tienen tributo cargado, o consta verificado que no lo tienen."""
    from grid_core.comunidades import CANONICAS

    d = catalogo()
    con_tributo = {t.get("comunidad") for t in d["tributos"] if t.get("comunidad")}
    sin_gravar = {c["comunidad"] for c in d["sin_tributo_propio_sobre_generacion"]}

    for comunidad in CANONICAS:
        assert comunidad in con_tributo or comunidad in sin_gravar, comunidad


def test_ningun_tributo_autonomico_grava_hoy_el_almacenamiento():
    """Hallazgo del mapa completo: el BESS queda fuera de los 17 tributos."""
    autonomicos = [t for t in catalogo()["tributos"] if t["ambito"] == "autonomico"]

    for t in autonomicos:
        assert "BESS" not in t.get("aplica_a", [])


def test_el_pais_vasco_tiene_canon_aunque_no_salga_en_el_compendio_estatal():
    """Es foral: el mapa oficial del Ministerio solo cubre régimen común."""
    nombres = {t.nombre for t in tributos_de(comunidad="País Vasco")}

    assert "canon_renovables_pais_vasco_fv" in nombres


def test_madrid_no_tiene_ningun_tributo_propio():
    """Negativo absoluto: es la única comunidad de España sin tributos propios."""
    autonomicos = [
        t for t in tributos_de(comunidad="Madrid") if t.ambito == "autonomico"
    ]

    assert autonomicos == []
