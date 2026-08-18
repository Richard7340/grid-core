"""El camino entero de un proyecto: del aval a poder construir.

Hasta ahora el sistema sabía dos cosas por separado: el procedimiento de acceso y conexión
(estatal, RD 1183/2020) y el de autorización (autonómico). Un promotor no vive esa
separación: vive una sola secuencia que empieza depositando un aval y termina pudiendo
construir.

Y hay una diferencia entre las dos mitades que gobierna todo el módulo:

- **El acceso da plazos en días HÁBILES** (DA 2ª del RD 1183/2020). Convertirlos exige
  calendario laboral por provincia, así que no se convierten: se muestran como son.
- **Los hitos hasta RtB no son plazos de tramitación, son TOPES de caducidad.** El RDL
  23/2020 no dice cuánto se tarda: dice cuándo caduca el permiso si no has llegado. Un
  proyecto que los cumpla puede tardar mucho menos; uno que los incumpla pierde el
  permiso y el aval, sin más trámite. Presentarlos como "plazos" sería falsear la norma.
"""

from grid_core.tramitacion.camino import camino_hasta_rtb


def test_el_camino_empieza_por_el_aval_y_no_por_la_solicitud():
    """Sin acreditar la garantía no se inicia el procedimiento (art. 6.4)."""
    c = camino_hasta_rtb("Castilla y León", "FV")

    assert c.hitos[0].nombre == "deposito_garantia_previo"


def test_encadena_el_acceso_estatal_con_la_tramitacion_autonomica():
    c = camino_hasta_rtb("Castilla y León", "FV")

    ambitos = {h.ambito for h in c.hitos}
    assert "acceso_conexion" in ambitos
    assert "autonomico" in ambitos


def test_un_proyecto_de_transporte_recorre_el_plazo_de_transporte_y_no_el_de_distribucion():
    """60 días hábiles para REE, 30 para media tensión: son caminos distintos."""
    transporte = camino_hasta_rtb("Castilla y León", "FV", tension_kv=220)
    distribucion = camino_hasta_rtb("Castilla y León", "FV", tension_kv=20)

    nombres_t = [h.nombre for h in transporte.hitos]
    nombres_d = [h.nombre for h in distribucion.hitos]
    assert "propuesta_previa_transporte" in nombres_t
    assert "propuesta_previa_transporte" not in nombres_d
    assert "propuesta_previa_media_tension" in nombres_d


def test_los_plazos_del_acceso_se_dan_en_dias_habiles_sin_convertir():
    """Convertir a naturales exigiría calendario por provincia: se muestran como son."""
    c = camino_hasta_rtb("Castilla y León", "FV", tension_kv=220)

    propuesta = next(h for h in c.hitos if h.nombre == "propuesta_previa_transporte")
    assert propuesta.plazo_dias_habiles == 60
    assert propuesta.plazo_meses is None


def test_los_topes_de_caducidad_no_se_presentan_como_plazos_de_tramitacion():
    """El RDL 23/2020 dice cuándo CADUCA, no cuánto se tarda. La diferencia importa."""
    c = camino_hasta_rtb("Castilla y León", "FV")

    tope = next(h for h in c.topes_de_caducidad if "explotacion" in h.nombre)
    assert tope.meses_desde_acceso == 60
    assert tope.es_tope_de_caducidad is True


def test_el_camino_dice_que_garantia_hay_que_depositar_por_tecnologia():
    """40 €/kW en generación; el almacenamiento ya no deposita aval sino que paga."""
    solar = camino_hasta_rtb("Castilla y León", "FV")
    baterias = camino_hasta_rtb("Castilla y León", "BESS")

    assert solar.garantia.importe_eur_kw == 40
    assert solar.garantia.tipo == "aval"
    assert baterias.garantia.tipo == "pago_mensual"


def test_la_hibridacion_deposita_la_mitad():
    c = camino_hasta_rtb("Castilla y León", "BESS_HIB")

    assert c.garantia.importe_eur_kw == 20


def test_una_comunidad_sin_normativa_cargada_conserva_el_tramo_estatal(monkeypatch):
    """El acceso es estatal: se sabe aunque no tengamos la legislación de esa comunidad.

    Se simula el hueco en vez de nombrar una comunidad real porque ya están las 17: si
    mañana entra una norma nueva y hay que rehacer una ficha, este comportamiento tiene
    que seguir probado sin depender de qué comunidad esté a medias.
    """
    monkeypatch.setattr("grid_core.tramitacion.camino.fichas", list)

    c = camino_hasta_rtb("Canarias", "FV")

    assert any(h.ambito == "acceso_conexion" for h in c.hitos)
    assert c.tramo_autonomico_cargado is False


def test_canarias_ya_trae_su_tramo_autonomico():
    """Antes era el ejemplo de comunidad sin cargar. Ya no queda ninguna."""
    c = camino_hasta_rtb("Canarias", "FV")

    assert c.tramo_autonomico_cargado is True
    assert any(h.ambito != "acceso_conexion" for h in c.hitos)


def test_avisa_de_que_el_silencio_del_gestor_no_otorga_el_permiso():
    """Es el malentendido más caro del procedimiento y va escrito en el resultado."""
    c = camino_hasta_rtb("Castilla y León", "FV")

    assert "cnmc" in c.aviso_de_silencio.lower()
    assert "un mes" in c.aviso_de_silencio.lower() or "1 mes" in c.aviso_de_silencio.lower()


def test_cada_hito_conserva_la_norma_y_el_articulo_que_lo_impone():
    c = camino_hasta_rtb("Castilla y León", "FV")

    for hito in c.hitos:
        assert hito.articulo
        assert hito.norma
