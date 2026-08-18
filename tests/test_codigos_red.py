"""Qué le exige la red a un proyecto por el hecho de ser del tamaño que es.

Los códigos de red son los costes que aparecen tarde. Un promotor cierra el presupuesto
de EPC y luego descubre que su categoría le obliga a soportar huecos de tensión, a
compensar reactiva en el punto de conexión o a estar adscrito a un centro de control.

Dos cosas gobiernan este módulo:

- **La categoría la decide el país, no Europa.** España fijó umbrales muy por debajo del
  techo del Reglamento: tipo C desde 5 MW cuando Europa permite hasta 50. Un parque de
  6 MW es aquí tipo C y arrastra regulación potencia-frecuencia y modelos de simulación.

- **Los escalones no coinciden con las categorías.** El de la reactiva está en 15 MW y el
  del centro de control en 5 MW, y ninguno de los dos es frontera de categoría. Son los
  dos sitios donde el presupuesto salta sin que cambie la letra.
"""

import pytest

from grid_core.red.codigos import (
    categoria_de, escalones_que_cruza, exigencias_de, potencia_agregada,
)


# ---------------------------------------------------------------------------
# La categoría: qué letra le toca al proyecto
# ---------------------------------------------------------------------------

def test_una_planta_de_seis_megavatios_ya_es_tipo_c():
    """El umbral español está en 5 MW. El europeo permitiría hasta 50."""
    assert categoria_de(potencia_mw=6, tension_kv=20) == "C"


def test_la_misma_planta_seria_tipo_b_con_el_techo_europeo():
    """No es una queja: es la razón de que un proyecto español cargue más requisitos."""
    from grid_core.red.codigos import techo_europeo

    assert techo_europeo()["c_mw"] == 50


def test_por_encima_de_cincuenta_megavatios_es_tipo_d():
    assert categoria_de(potencia_mw=60, tension_kv=45) == "D"


def test_conectar_en_alta_tension_convierte_en_tipo_d_aunque_sea_pequeno():
    """A partir de 110 kV es tipo D sin mirar la potencia."""
    assert categoria_de(potencia_mw=3, tension_kv=132) == "D"


def test_una_instalacion_domestica_es_tipo_a():
    assert categoria_de(potencia_mw=0.05, tension_kv=0.4) == "A"


def test_los_umbrales_insulares_son_mucho_mas_bajos():
    """En territorios no peninsulares, tipo C empieza en 1 MW y no en 5."""
    assert categoria_de(potencia_mw=3, tension_kv=20, peninsular=False) == "C"
    assert categoria_de(potencia_mw=3, tension_kv=20, peninsular=True) == "B"


def test_en_insular_la_frontera_de_tension_baja_a_sesenta_y_seis():
    assert categoria_de(potencia_mw=2, tension_kv=66, peninsular=False) == "D"


def test_por_debajo_del_minimo_no_hay_categoria():
    """Menos de 0,8 kW no es módulo significativo: no le aplica el código."""
    assert categoria_de(potencia_mw=0.0005, tension_kv=0.4) is None


# ---------------------------------------------------------------------------
# La agregación: lo que de verdad decide la letra
# ---------------------------------------------------------------------------

def test_dos_plantas_de_la_misma_unidad_economica_suman():
    """Partir un proyecto en dos no baja la categoría si comparten conexión."""
    assert potencia_agregada([3, 3], comparten_punto_de_conexion=True) == 6


def test_partir_el_proyecto_no_sirve_para_esquivar_la_categoria():
    """Dos de 3 MW que suman 6 son tipo C, aunque por separado serían tipo B."""
    total = potencia_agregada([3, 3], comparten_punto_de_conexion=True)

    assert categoria_de(potencia_mw=total, tension_kv=20) == "C"
    assert categoria_de(potencia_mw=3, tension_kv=20) == "B"


def test_sin_punto_de_conexion_comun_no_se_agrega():
    assert potencia_agregada([3, 3], comparten_punto_de_conexion=False) == 3


def test_en_baja_tension_no_se_agrega():
    """Los parques conectados a 1.000 V o menos quedan fuera de la regla."""
    assert potencia_agregada(
        [0.3, 0.3], comparten_punto_de_conexion=True, tension_kv=0.4
    ) == 0.3


# ---------------------------------------------------------------------------
# Qué le exigen, y qué de eso cuesta dinero
# ---------------------------------------------------------------------------

def test_un_tipo_c_arrastra_la_regulacion_potencia_frecuencia():
    """Es el requisito que reserva el 8% de la potencia: no es gratis."""
    e = exigencias_de(potencia_mw=6, tension_kv=20)

    assert "mrpf" in e.requisitos


def test_un_tipo_b_no_arrastra_la_regulacion_potencia_frecuencia():
    e = exigencias_de(potencia_mw=3, tension_kv=20)

    assert "mrpf" not in e.requisitos


def test_todo_el_mundo_tiene_que_soportar_huecos_de_tension():
    """Desde el 12/05/2026 alcanza también al tipo A."""
    pequena = exigencias_de(potencia_mw=0.05, tension_kv=0.4)

    assert "huecos_de_tension" in pequena.requisitos


def test_se_distingue_lo_que_es_capex_de_lo_que_es_solo_ajuste():
    """Ajustar una protección no cuesta lo mismo que comprar un STATCOM."""
    e = exigencias_de(potencia_mw=6, tension_kv=20)

    assert "capacidad_de_reactiva" in e.con_capex
    assert "rangos_de_frecuencia" not in e.con_capex


def test_cada_exigencia_conserva_su_norma_y_su_articulo():
    """Un requisito sin norma detrás es una opinión."""
    e = exigencias_de(potencia_mw=6, tension_kv=20)

    for nombre in e.requisitos:
        assert e.norma_de[nombre]["norma"]
        assert e.norma_de[nombre]["articulo"]


# ---------------------------------------------------------------------------
# Los escalones: donde salta el presupuesto sin cambiar de letra
# ---------------------------------------------------------------------------

def test_a_partir_de_quince_megavatios_la_reactiva_pasa_a_regimen_completo():
    """No es frontera de categoría: los dos son tipo C, pero uno paga más."""
    catorce = escalones_que_cruza(potencia_mw=14)
    dieciseis = escalones_que_cruza(potencia_mw=16)

    assert "reactiva_regimen_completo" not in catorce
    assert "reactiva_regimen_completo" in dieciseis


def test_por_encima_de_cinco_megavatios_hace_falta_centro_de_control():
    assert "centro_de_control" in escalones_que_cruza(potencia_mw=6)
    assert "centro_de_control" not in escalones_que_cruza(potencia_mw=4)


def test_en_insular_el_centro_de_control_se_exige_desde_medio_megavatio():
    assert "centro_de_control" in escalones_que_cruza(potencia_mw=1, peninsular=False)
    assert "centro_de_control" not in escalones_que_cruza(potencia_mw=1)


def test_las_telemedidas_empiezan_en_un_megavatio():
    assert "telemedidas" in escalones_que_cruza(potencia_mw=2)
    assert "telemedidas" not in escalones_que_cruza(potencia_mw=0.5)


def test_un_proyecto_de_veinte_megavatios_cruza_los_tres_escalones():
    cruzados = escalones_que_cruza(potencia_mw=20)

    assert set(cruzados) == {"telemedidas", "centro_de_control", "reactiva_regimen_completo"}


# ---------------------------------------------------------------------------
# El almacenamiento: no cumple los dos códigos, cumple uno en los dos sentidos
# ---------------------------------------------------------------------------

def test_el_almacenamiento_no_esta_sujeto_al_codigo_de_demanda():
    """El DCC lo excluye expresamente en su art. 3.2.b). Es un error frecuente."""
    e = exigencias_de(potencia_mw=10, tension_kv=20, tecnologia="BESS")

    assert e.cumple_dcc is False
    assert e.cumple_rfg is True


def test_el_almacenamiento_cumple_los_requisitos_tambien_absorbiendo():
    e = exigencias_de(potencia_mw=10, tension_kv=20, tecnologia="BESS")

    assert "absor" in e.nota_almacenamiento.lower()


def test_el_almacenamiento_se_clasifica_por_su_potencia_de_inyeccion():
    """Cargando puede mover otra potencia: la que cuenta para la letra es la de inyectar."""
    e = exigencias_de(potencia_mw=10, tension_kv=20, tecnologia="BESS")

    assert e.categoria == "C"


def test_el_almacenamiento_esta_exento_de_certificaciones():
    e = exigencias_de(potencia_mw=10, tension_kv=20, tecnologia="BESS")

    assert e.exento_de_certificaciones is True


def test_una_fotovoltaica_no_hereda_las_exenciones_del_almacenamiento():
    e = exigencias_de(potencia_mw=10, tension_kv=20, tecnologia="FV")

    assert e.exento_de_certificaciones is False


# ---------------------------------------------------------------------------
# Lo que NO hay que dar por bueno
# ---------------------------------------------------------------------------

def test_no_se_inventa_ningun_coste():
    """No hay ni una cifra publicada con respaldo de lo que cuesta cumplir esto."""
    e = exigencias_de(potencia_mw=6, tension_kv=20)

    assert e.coste_estimado_eur is None


def test_avisa_de_que_cumplir_libera_capacidad_en_el_nudo():
    """La única magnitud oficial va en sentido contrario al coste, y es enorme."""
    from grid_core.red.codigos import efecto_en_capacidad_de_acceso

    assert "decenas de MW" in efecto_en_capacidad_de_acceso()["cita"]


def test_lo_que_esta_en_tramitacion_no_se_mezcla_con_lo_vigente():
    """El RD de febrero de 2026 mete huecos a la demanda, pero aún no es derecho."""
    from grid_core.red.codigos import en_tramitacion

    pendientes = en_tramitacion()
    assert pendientes
    for p in pendientes:
        assert p["estado"] != "vigente"


def test_la_demanda_no_se_clasifica_por_letras():
    """La clasificación A-D es del código de generación, no del de demanda."""
    from grid_core.red.codigos import exigencias_de_demanda

    d = exigencias_de_demanda(potencia_mw=25)

    assert d.categoria is None
    assert d.afeccion_significativa is True


@pytest.mark.parametrize("potencia", [0, -5])
def test_una_potencia_imposible_revienta_en_vez_de_devolver_una_letra(potencia):
    """Devolver 'A' ante un dato roto sería peor que fallar."""
    with pytest.raises(ValueError):
        categoria_de(potencia_mw=potencia, tension_kv=20)
