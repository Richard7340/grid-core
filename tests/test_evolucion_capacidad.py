"""Qué capacidad se libera y se ocupa cada mes, comparando fotos consecutivas.

El gestor de red publica la foto de hoy. Nadie publica la película. Pero guardando las
fotos mes a mes, la diferencia entre dos aparece sola: este nudo tenía 40 MW libres en
marzo y tiene 95 en abril, luego se liberaron 55.

Ese dato vale porque un nudo saturado que empieza a soltar capacidad es una oportunidad
antes de que se entere nadie, y un nudo que se llena rápido es una carrera perdida.

El cuidado central del módulo: **una diferencia dice CUÁNTO, no POR QUÉ.** Que aparezcan
55 MW puede ser un permiso caducado, una ampliación de red o un recálculo del gestor. El
módulo mide y se calla la causa, porque atribuirla sería inventar.
"""

from grid_core.red.evolucion import Foto, evolucion_de_nudo, resumen_por_comunidad


def test_cuando_sube_la_capacidad_disponible_se_registra_como_liberada():
    fotos = [
        Foto(nudo="ELIANA", periodo="2026-03", disponible_mw=40.0),
        Foto(nudo="ELIANA", periodo="2026-04", disponible_mw=95.0),
    ]

    cambios = evolucion_de_nudo(fotos)

    assert cambios[0].delta_mw == 55.0
    assert cambios[0].sentido == "liberada"


def test_cuando_baja_se_registra_como_ocupada():
    fotos = [
        Foto(nudo="ELIANA", periodo="2026-03", disponible_mw=95.0),
        Foto(nudo="ELIANA", periodo="2026-04", disponible_mw=20.0),
    ]

    cambios = evolucion_de_nudo(fotos)

    assert cambios[0].delta_mw == -75.0
    assert cambios[0].sentido == "ocupada"


def test_un_mes_sin_cambio_no_genera_ruido():
    fotos = [
        Foto(nudo="ELIANA", periodo="2026-03", disponible_mw=40.0),
        Foto(nudo="ELIANA", periodo="2026-04", disponible_mw=40.0),
    ]

    assert evolucion_de_nudo(fotos) == []


def test_los_periodos_se_ordenan_aunque_lleguen_desordenados():
    """El orden lo manda el calendario, no el orden en que salieron de la consulta."""
    fotos = [
        Foto(nudo="ELIANA", periodo="2026-04", disponible_mw=95.0),
        Foto(nudo="ELIANA", periodo="2026-02", disponible_mw=10.0),
        Foto(nudo="ELIANA", periodo="2026-03", disponible_mw=40.0),
    ]

    cambios = evolucion_de_nudo(fotos)

    assert [c.periodo for c in cambios] == ["2026-03", "2026-04"]


def test_la_primera_aparicion_de_un_nudo_no_es_una_liberacion():
    """Que empecemos a mirar un nudo no significa que acabe de soltar capacidad."""
    fotos = [Foto(nudo="NUEVO", periodo="2026-04", disponible_mw=120.0)]

    assert evolucion_de_nudo(fotos) == []


def test_un_hueco_en_la_serie_se_marca_para_no_atribuirlo_a_un_solo_mes():
    """Si falta el dato de abril, el salto de marzo a mayo son dos meses, no uno."""
    fotos = [
        Foto(nudo="ELIANA", periodo="2026-03", disponible_mw=40.0),
        Foto(nudo="ELIANA", periodo="2026-05", disponible_mw=95.0),
    ]

    cambio = evolucion_de_nudo(fotos)[0]

    assert cambio.meses_transcurridos == 2
    assert cambio.es_mes_a_mes is False


def test_un_cambio_nunca_afirma_por_que_paso():
    """Atribuir la causa sin cruzarla con un boletín sería inventar."""
    fotos = [
        Foto(nudo="ELIANA", periodo="2026-03", disponible_mw=40.0),
        Foto(nudo="ELIANA", periodo="2026-04", disponible_mw=95.0),
    ]

    cambio = evolucion_de_nudo(fotos)[0]

    assert cambio.causa is None
    assert "no" in cambio.aviso_de_causa.lower()


# ---------------------------------------------------------------------------
# Agregado por comunidad: la foto que le interesa a un desarrollador
# ---------------------------------------------------------------------------

FOTOS = [
    Foto(nudo="A", periodo="2026-03", disponible_mw=40.0, ccaa="Aragón"),
    Foto(nudo="A", periodo="2026-04", disponible_mw=90.0, ccaa="Aragón"),   # +50
    Foto(nudo="B", periodo="2026-03", disponible_mw=100.0, ccaa="Aragón"),
    Foto(nudo="B", periodo="2026-04", disponible_mw=70.0, ccaa="Aragón"),   # -30
    Foto(nudo="C", periodo="2026-03", disponible_mw=10.0, ccaa="Extremadura"),
    Foto(nudo="C", periodo="2026-04", disponible_mw=35.0, ccaa="Extremadura"),  # +25
]


def test_el_resumen_separa_lo_liberado_de_lo_ocupado_en_vez_de_compensarlo():
    """Neto cero puede esconder 50 liberados y 50 ocupados: no es lo mismo que nada."""
    resumen = resumen_por_comunidad(FOTOS)

    aragon = resumen[("Aragón", "2026-04")]
    assert aragon["liberada_mw"] == 50.0
    assert aragon["ocupada_mw"] == 30.0
    assert aragon["neto_mw"] == 20.0


def test_el_resumen_cuenta_cuantos_nudos_se_movieron():
    resumen = resumen_por_comunidad(FOTOS)

    assert resumen[("Aragón", "2026-04")]["nudos_con_cambio"] == 2
    assert resumen[("Extremadura", "2026-04")]["nudos_con_cambio"] == 1


def test_una_comunidad_sin_movimiento_no_aparece_inventada():
    resumen = resumen_por_comunidad(FOTOS)

    assert ("Galicia", "2026-04") not in resumen
