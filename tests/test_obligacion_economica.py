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

def test_un_almacenamiento_ya_no_deposita_aval_sino_que_paga_cada_mes():
    """El art. 23 bis fue derogado el 22/03/2026 y sustituido por un pago recurrente."""
    o = obligacion_economica("BESS", potencia_mw=10, tension_kv=132)

    assert o.tipo == "prestacion_mensual"
    assert o.admite_poliza is False
    assert o.efecto_financiero == "gasto_recurrente"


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
    o = obligacion_economica("BESS", potencia_mw=10, tension_kv=132)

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
    """Un almacenamiento pequeño en 20 kV paga; uno grande en baja tensión no."""
    pequeno_en_media = obligacion_economica("BESS", potencia_mw=1, tension_kv=20)

    assert pequeno_en_media.tipo == "prestacion_mensual"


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
