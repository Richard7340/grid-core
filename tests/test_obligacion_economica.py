"""Qué tiene que poner un proyecto por acceder a la red, y de qué forma.

Un promotor pregunta "¿cuánto aval me piden?" y la respuesta ya no es un número: desde el
22 de marzo de 2026 depende de qué ES su proyecto a ojos de la ley. Y esa diferencia no
es contable, es de caja:

- Una **garantía** se puede constituir en efectivo, con aval bancario o con seguro de
  caución. El promotor elige, y con póliza no inmoviliza capital: paga una prima anual.
- Una **prestación mensual** no admite forma alguna. Es un pago, y punto.

Lo que decide cuál te toca NO es la tecnología sino la **naturaleza jurídica** del
proyecto: producción, almacenamiento, demanda o hibridación. Una fotovoltaica y un
electrolizador pueden tener la misma potencia y estar en polos opuestos del régimen,
porque uno produce y el otro consume.
"""

from grid_core.finanzas.obligacion import obligacion_economica


# ---------------------------------------------------------------------------
# Generación: garantía, y por tanto se puede pagar con póliza
# ---------------------------------------------------------------------------

def test_una_fotovoltaica_deposita_garantia_de_cuarenta_euros_por_kilovatio():
    o = obligacion_economica("FV", potencia_mw=50)

    assert o.tipo == "garantia"
    assert o.importe_eur_kw == 40
    assert o.importe_total_eur == 2_000_000


def test_una_garantia_admite_poliza_y_no_obliga_a_inmovilizar_capital():
    """Es la pregunta que de verdad importa para el modelo financiero."""
    o = obligacion_economica("FV", potencia_mw=50)

    assert o.admite_poliza is True
    assert o.efecto_financiero == "a_eleccion_del_promotor"


def test_la_eolica_va_por_el_mismo_regimen_que_la_solar():
    """Ambas son producción: la tecnología no cambia la obligación."""
    assert obligacion_economica("EOL", potencia_mw=50).tipo == "garantia"


# ---------------------------------------------------------------------------
# Hibridación: la mitad
# ---------------------------------------------------------------------------

def test_la_hibridacion_deposita_la_mitad():
    o = obligacion_economica("BESS_HIB", potencia_mw=10)

    assert o.importe_eur_kw == 20
    assert o.admite_poliza is True


# ---------------------------------------------------------------------------
# Almacenamiento y demanda: prestación mensual, sin póliza posible
# ---------------------------------------------------------------------------

def test_un_almacenamiento_que_inyecta_deposita_UNA_garantia_no_dos():
    """Verificado: el art. 23 bis (aval de demanda) fue DEROGADO el 22/03/2026.

    Un BESS que inyecta tiene dos permisos (art. 26.6), pero hoy solo deposita la garantía
    por su vertiente de GENERACIÓN. Y la DT 5ª del RDL 7/2026 permite recuperar el aval de
    demanda ya depositado a los dos meses, lo que confirma la lectura.
    """
    o = obligacion_economica("BESS", potencia_mw=10, tension_kv=132)

    assert o.tipo == "garantia"
    assert o.importe_eur_kw == 40
    assert o.admite_poliza is True


def test_un_almacenamiento_que_no_adapte_sus_permisos_si_pagaria_la_prestacion():
    """DT 6ª del RDL 7/2026: es un interruptor, no un coste fijo."""
    o = obligacion_economica("BESS", potencia_mw=10, tension_kv=132,
                             adaptado_a_acceso_flexible=False)

    assert o.tipo == "prestacion_mensual"
    assert "DT 6" in o.articulo or "disposición transitoria sexta" in o.articulo.lower()


def test_un_centro_de_datos_paga_como_demanda_y_no_como_generacion():
    """Confundirlo con generación daría un aval que no existe y ningún gasto mensual."""
    o = obligacion_economica("DC", potencia_mw=100, tension_kv=220)

    assert o.tipo == "prestacion_mensual"
    assert o.naturaleza == "demanda"


def test_un_electrolizador_tambien_es_demanda():
    """El hidrógeno no es instalación de producción eléctrica: consume."""
    o = obligacion_economica("H2", potencia_mw=20, tension_kv=66)

    assert o.naturaleza == "demanda"


def test_la_prestacion_mensual_no_da_importe_cerrado_porque_depende_del_peaje():
    """Sale del término de potencia del peaje por un factor k: no es un €/kW fijo."""
    o = obligacion_economica("DC", potencia_mw=10, tension_kv=132)

    assert o.importe_eur_kw is None
    assert "peaje" in o.como_se_calcula.lower()


# ---------------------------------------------------------------------------
# El umbral que dispara la prestación es de TENSIÓN, no de potencia
# ---------------------------------------------------------------------------

def test_por_debajo_de_un_kilovoltio_no_hay_prestacion():
    """El art. 11 del RDL 7/2026 arranca en 1 kV, y por debajo ni siquiera hay autorización."""
    o = obligacion_economica("BESS", potencia_mw=0.05, tension_kv=0.4)

    assert o.tipo == "exento"


def test_el_umbral_de_la_prestacion_es_de_tension_y_no_de_tamano():
    """Una demanda pequeña en 20 kV paga; una grande en baja tensión no.

    El art. 11 NO establece umbral de potencia: el único criterio de sujeción es que el
    punto de conexión esté en 1 kV o más.
    """
    pequena_en_media = obligacion_economica("DC", potencia_mw=1, tension_kv=20)
    grande_en_baja = obligacion_economica("DC", potencia_mw=50, tension_kv=0.4)

    assert pequena_en_media.tipo == "prestacion_mensual"
    assert grande_en_baja.tipo == "exento"


# ---------------------------------------------------------------------------
# Exenciones de la garantía
# ---------------------------------------------------------------------------

def test_el_autoconsumo_pequeno_esta_exento_de_garantia():
    o = obligacion_economica("FV", potencia_mw=0.08, es_autoconsumo=True)

    assert o.tipo == "exento"
    assert "100 kW" in o.articulo or "23.2" in o.articulo


def test_un_autoconsumo_pequeno_dentro_de_una_agrupacion_grande_no_esta_exento():
    """La exención decae si la agrupación supera 1 MW: si no, se trocearía el aval."""
    o = obligacion_economica("FV", potencia_mw=0.08, es_autoconsumo=True, agrupacion_mw=3)

    assert o.tipo == "garantia"


# ---------------------------------------------------------------------------
# Todo lleva su fundamento
# ---------------------------------------------------------------------------

def test_cada_obligacion_dice_de_que_articulo_sale():
    for tecnologia in ("FV", "EOL", "BESS", "BESS_HIB", "DC", "H2"):
        o = obligacion_economica(tecnologia, potencia_mw=10, tension_kv=132)

        assert o.norma and o.articulo


def test_avisa_de_que_un_almacenamiento_que_inyecta_tiene_dos_permisos():
    """Tiene permiso de generación Y de demanda (art. 26.6): la duda de si paga los dos."""
    o = obligacion_economica("BESS", potencia_mw=10, tension_kv=132)

    assert "generaci" in o.aviso.lower()



# ---------------------------------------------------------------------------
# La prestación no es dinero perdido
# ---------------------------------------------------------------------------

def test_la_prestacion_es_pago_anticipado_de_peajes_y_no_coste_hundido():
    """Art. 11.4: se minora al 100% el primer año y hasta el 80% los siguientes."""
    o = obligacion_economica("DC", potencia_mw=100, tension_kv=220)

    assert o.es_recuperable is True
    assert "peaje" in o.recuperacion.lower()


def test_una_garantia_ejecutada_se_pierde_igual_sea_cual_sea_su_forma():
    """El garante repercute los 40 €/kW: la póliza abarata portarla, no perderla."""
    o = obligacion_economica("FV", potencia_mw=50)

    assert "repercut" in o.riesgo_de_perdida.lower() or "ejecut" in o.riesgo_de_perdida.lower()


def test_dice_de_que_formas_se_puede_constituir_una_garantia():
    o = obligacion_economica("FV", potencia_mw=50)

    formas = {f.nombre for f in o.formas}
    assert {"efectivo", "aval_entidad_credito", "seguro_caucion", "valores_deuda_estado"} <= formas


def test_los_valores_de_deuda_conservan_su_cupon_y_el_efectivo_no():
    """Art. 34.4 frente a art. 18 del RD 937/2020: misma inmovilización, coste distinto."""
    o = obligacion_economica("FV", potencia_mw=50)

    efectivo = next(f for f in o.formas if f.nombre == "efectivo")
    valores = next(f for f in o.formas if f.nombre == "valores_deuda_estado")
    assert efectivo.conserva_rendimiento is False
    assert valores.conserva_rendimiento is True


def test_el_aval_es_de_duracion_indefinida_por_ley():
    """Art. 24.b: no se puede modelar con vencimiento automático a cinco años."""
    o = obligacion_economica("FV", potencia_mw=50)

    aval = next(f for f in o.formas if f.nombre == "aval_entidad_credito")
    assert aval.duracion_maxima_anos is None


def test_el_seguro_de_caucion_tiene_tope_legal_de_diez_anos():
    """Art. 29.c: suficiente para los 5 años ordinarios, no para bombeo a 12."""
    o = obligacion_economica("FV", potencia_mw=50)

    caucion = next(f for f in o.formas if f.nombre == "seguro_caucion")
    assert caucion.duracion_maxima_anos == 10


def test_avisa_de_que_las_formas_admitidas_cambian_segun_la_comunidad():
    """Castilla y León admite fianza y fondos; Andalucía y Galicia solo tres modalidades."""
    o = obligacion_economica("FV", potencia_mw=50)

    assert "comunidad" in o.aviso_de_formas.lower() or "ccaa" in o.aviso_de_formas.lower()
