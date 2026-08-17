"""De dónde saca el dinero un almacenamiento, además del arbitraje diario.

Nuestro motor solo veía el mercado diario, y eso deja fuera buena parte del ingreso. En
2025 los servicios de ajuste supusieron 15,78 €/MWh sobre la demanda frente a los 67,60
del diario, y el reparto sorprende: **el dinero grande está en restricciones técnicas**,
no en la banda de secundaria que todo el mundo nombra.

Dos cosas gobiernan este módulo:

- **El apilamiento tiene un límite físico, no jurídico.** No hay prohibición de cobrar de
  varios mercados; lo que no se puede es vender dos veces el mismo megavatio-hora. Sumar
  las líneas sin restricción daría ingresos que ningún activo puede capturar.

- **Los requisitos de entrada excluyen proyectos.** La barrera de la banda de secundaria
  no es el mínimo de 1 MW por unidad, son los 100 MW por PROVEEDOR. Un BESS de 10 MW no
  accede solo. Prometerle ese ingreso sin decirlo es prometer algo que no puede capturar.
"""

from grid_core.mercado.ajuste import (
    accesible_para, ingresos_potenciales, servicios, servicio,
)


# ---------------------------------------------------------------------------
# Qué servicios existen y cuáles pagan
# ---------------------------------------------------------------------------

def test_la_regulacion_primaria_no_paga_nada():
    """Obligatoria y NO retribuida: consume capacidad sin generar ingreso."""
    p = servicio("regulacion_primaria")

    assert p.retribuido is False


def test_el_mercado_de_gestion_de_desvios_esta_extinto():
    """Trampa real: sus indicadores siguen vivos en ESIOS con la descripción sin actualizar."""
    g = servicio("gestion_de_desvios")

    assert g.estado == "extinto"


def test_las_restricciones_tecnicas_son_obligatorias_para_el_almacenamiento():
    r = servicio("restricciones_tecnicas")

    assert r.obligatorio is True
    assert "BESS" in r.participa


# ---------------------------------------------------------------------------
# Dónde está el dinero de verdad
# ---------------------------------------------------------------------------

def test_las_restricciones_pagan_mas_que_la_banda_de_secundaria():
    """13,88 €/MWh frente a 3,19: es el hallazgo que cambia la prioridad del motor."""
    restricciones = servicio("restricciones_tecnicas")
    banda = servicio("banda_secundaria")

    assert restricciones.coste_demanda_2025_eur_mwh > banda.coste_demanda_2025_eur_mwh


def test_los_precios_de_ajuste_superan_con_mucho_al_mercado_diario():
    """165 €/MWh en fase I y 248 en tiempo real, contra 67,60 del diario en 2025."""
    r = servicio("restricciones_tecnicas")

    assert r.precio_medio_2025_eur_mwh["pdbf_f1_subir"] > 67.60 * 2
    assert r.precio_medio_2025_eur_mwh["tiempo_real_subir"] > 67.60 * 3


def test_las_restricciones_son_locacionales_y_las_demas_no():
    """Dependen del nudo: es la ventaja que un modelo genérico no puede replicar."""
    assert servicio("restricciones_tecnicas").es_locacional is True
    assert servicio("terciaria").es_locacional is False


# ---------------------------------------------------------------------------
# Quién puede entrar de verdad
# ---------------------------------------------------------------------------

def test_un_bess_pequeno_no_accede_solo_a_la_banda_de_secundaria():
    """La barrera son 100 MW por PROVEEDOR, no 1 MW por unidad."""
    r = accesible_para("banda_secundaria", potencia_mw=10)

    assert r.accesible is False
    assert "100" in r.motivo


def test_ese_mismo_bess_si_entra_en_terciaria():
    """Solo pide 1 MW: es la puerta de entrada real de un proyecto pequeño."""
    assert accesible_para("terciaria", potencia_mw=10).accesible is True


def test_un_proyecto_grande_si_alcanza_la_banda_por_su_cuenta():
    assert accesible_para("banda_secundaria", potencia_mw=150).accesible is True


def test_se_puede_entrar_en_banda_a_traves_de_un_representante():
    """La cartera de un tercero sí alcanza los 100 MW aunque el proyecto no."""
    r = accesible_para("banda_secundaria", potencia_mw=10, via_representante=True)

    assert r.accesible is True
    assert "representante" in r.motivo.lower() or "cartera" in r.motivo.lower()


def test_las_restricciones_no_tienen_barrera_porque_son_obligatorias():
    assert accesible_para("restricciones_tecnicas", potencia_mw=5).accesible is True


# ---------------------------------------------------------------------------
# El apilamiento: lo que se puede sumar y lo que no
# ---------------------------------------------------------------------------

def test_los_ingresos_potenciales_excluyen_lo_que_el_proyecto_no_puede_capturar():
    """Un BESS de 10 MW no debe ver la banda de secundaria entre sus ingresos."""
    r = ingresos_potenciales("BESS", potencia_mw=10)

    assert "terciaria" in r.accesibles
    assert "banda_secundaria" in r.no_accesibles


def test_un_bess_grande_si_ve_la_banda_entre_sus_ingresos():
    r = ingresos_potenciales("BESS", potencia_mw=150)

    assert "banda_secundaria" in r.accesibles


def test_los_servicios_no_retribuidos_no_cuentan_como_ingreso():
    r = ingresos_potenciales("BESS", potencia_mw=150)

    assert "regulacion_primaria" not in r.accesibles


def test_una_fotovoltaica_no_accede_a_los_servicios_de_demanda():
    """El servicio de respuesta activa de la demanda es solo para consumo."""
    r = ingresos_potenciales("FV", potencia_mw=50)

    assert "srad" not in r.accesibles


def test_avisa_de_que_el_apilamiento_no_es_una_suma():
    """El límite es físico: el mismo MWh no se vende dos veces."""
    r = ingresos_potenciales("BESS", potencia_mw=150)

    assert "no" in r.aviso_de_apilamiento.lower()
    assert "dos veces" in r.aviso_de_apilamiento or "física" in r.aviso_de_apilamiento.lower()


def test_cada_servicio_conserva_su_norma_y_su_procedimiento():
    for s in servicios():
        assert s.norma
