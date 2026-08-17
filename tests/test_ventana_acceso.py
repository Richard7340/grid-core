"""Datar hacia atrás el permiso de acceso de un proyecto que aparece en el boletín.

Nadie publica cuándo se concedió un permiso de acceso. Pero el RDL 23/2020 obliga a
solicitar la autorización administrativa previa dentro de los 6 meses siguientes, y esa
solicitud SÍ sale en el boletín. De ahí se puede acotar hacia atrás.

Lo que se obtiene es una VENTANA, no una fecha, y esa distinción manda en todo el módulo:
si un proyecto sale a información pública en marzo de 2026, su permiso de acceso está en
algún punto entre septiembre de 2025 y marzo de 2026. Ni un día más preciso.

**Para qué NO sirve:** para medir cuánto tarda la distribuidora. El plazo de 6 meses corre
desde que CONCEDEN el permiso, así que acota la concesión, no la solicitud, y lo que tarda
el gestor es justo lo que hay entre las dos.

**Para qué sí:** para saber cuándo CADUCA. El mismo artículo da 60 meses hasta la
autorización de explotación. Datando el acceso se puede estimar cuándo vence, y con ello
qué capacidad va a volver al mercado. Eso no lo publica nadie.
"""

from datetime import date

from grid_core.tramitacion.ventana import ventana_de_acceso


def test_acota_el_permiso_de_acceso_hacia_atras_desde_la_solicitud():
    """6 meses de margen: la solicitud de marzo sitúa el acceso desde septiembre."""
    v = ventana_de_acceso(date(2026, 3, 15))

    assert v.desde == date(2025, 9, 15)
    assert v.hasta == date(2026, 3, 15)


def test_la_ventana_de_los_permisos_antiguos_es_mas_estrecha():
    """Los de 2013-2017 tenían 3 meses, no 6: se les data con más precisión."""
    v = ventana_de_acceso(date(2026, 3, 15), cohorte="antiguos")

    assert v.desde == date(2025, 12, 15)
    assert v.incertidumbre_meses == 3


def test_la_ventana_dice_cuanta_incertidumbre_arrastra():
    v = ventana_de_acceso(date(2026, 3, 15))

    assert v.incertidumbre_meses == 6


def test_nunca_devuelve_una_fecha_unica_haciendose_pasar_por_exacta():
    v = ventana_de_acceso(date(2026, 3, 15))

    assert v.desde != v.hasta
    assert "ventana" in v.aviso.lower() or "no es una fecha" in v.aviso.lower()


# ---------------------------------------------------------------------------
# Lo que de verdad interesa: cuándo caduca y qué capacidad vuelve
# ---------------------------------------------------------------------------

def test_estima_cuando_caduca_el_permiso_arrastrando_la_misma_incertidumbre():
    """60 meses desde el acceso hasta la explotación (art. 1 RDL 23/2020)."""
    v = ventana_de_acceso(date(2026, 3, 15))

    assert v.caducidad_desde == date(2030, 9, 15)
    assert v.caducidad_hasta == date(2031, 3, 15)


def test_la_incertidumbre_no_se_estrecha_al_proyectar_a_cinco_anos():
    """Sumar 60 meses no hace la estimación más precisa: la ventana sigue siendo de 6."""
    v = ventana_de_acceso(date(2026, 3, 15))

    meses = (v.caducidad_hasta.year - v.caducidad_desde.year) * 12 + (
        v.caducidad_hasta.month - v.caducidad_desde.month
    )
    assert meses == 6


def test_un_permiso_que_ya_vencio_del_todo_se_marca_como_caducado():
    """Solicitud de 2019: los 60 meses vencieron incluso por el extremo más tardío."""
    v = ventana_de_acceso(date(2019, 1, 10), hoy=date(2026, 8, 17))

    assert v.estado == "caducado"


def test_un_permiso_en_su_ventana_de_vencimiento_se_marca_como_en_riesgo():
    """Hoy cae DENTRO de la ventana: puede haber caducado o no, y eso hay que decirlo."""
    v = ventana_de_acceso(date(2021, 11, 1), hoy=date(2026, 8, 17))

    assert v.estado == "en_riesgo"


def test_un_permiso_reciente_se_marca_como_vigente():
    v = ventana_de_acceso(date(2026, 3, 15), hoy=date(2026, 8, 17))

    assert v.estado == "vigente"


def test_un_permiso_en_riesgo_no_afirma_que_haya_caducado():
    """Decir 'caducado' a un permiso vivo mandaría a alguien a por un nudo ocupado."""
    v = ventana_de_acceso(date(2021, 11, 1), hoy=date(2026, 8, 17))

    assert v.estado != "caducado"
    assert v.caducado_con_seguridad is False


# ---------------------------------------------------------------------------
# Los límites, dichos en el propio dato
# ---------------------------------------------------------------------------

def test_avisa_de_que_las_prorrogas_y_los_pleitos_pueden_correr_el_plazo():
    v = ventana_de_acceso(date(2021, 11, 1))

    assert "suspend" in v.aviso.lower() or "prórroga" in v.aviso.lower()


def test_no_sirve_para_medir_a_la_distribuidora_y_el_modulo_lo_dice():
    """Es el error más fácil de cometer con este dato, y por eso va escrito dentro."""
    v = ventana_de_acceso(date(2026, 3, 15))

    assert v.no_sirve_para
