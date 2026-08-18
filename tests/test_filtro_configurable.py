"""El filtro obedeciendo a la configuración de cada usuario.

Es el último eslabón: el catálogo dice qué variables existen, la configuración dice cuáles
discriminan en TU búsqueda, y aquí el motor las obedece. Un fondo que solo mira capacidad y
una cooperativa que además exige suelo cercano dejan de ver el mismo mapa.

Lo que no puede pasar bajo ningún concepto: que desactivar un criterio produzca un «viable»
que parezca tan sólido como el que sí lo comprobó todo. Un viable con la mitad de los
criterios apagados es una hipótesis, no un resultado, y el veredicto tiene que decirlo.
"""

import pytest

from grid_core.analisis.criterio import Umbrales, evaluar
from grid_core.motor.catalogo import Configuracion


def _evaluar(criterios_activos=None, **cambios):
    base = dict(
        tecnologia="FV",
        potencia_mw=20.0,
        capacidad_nudo_mw=100.0,
        superficie_libre_ha=200.0,
        distancia_nudo_m=500.0,
        tir=None,
        bloqueantes_comprobados=True,
        umbrales=Umbrales(modo="tecnico"),
    )
    base.update(cambios)
    return evaluar(criterios_activos=criterios_activos, **base)


# ---------------------------------------------------------------------------
# Sin configuración, todo sigue como estaba
# ---------------------------------------------------------------------------

def test_sin_configuracion_se_comprueba_todo():
    """No romper lo que ya funciona: quien no configure nada, lo mira todo."""
    v = _evaluar(capacidad_nudo_mw=5.0)

    assert v.decision == "descartada"


def test_sin_configuracion_un_caso_bueno_sigue_siendo_viable():
    assert _evaluar().decision == "viable"


# ---------------------------------------------------------------------------
# Desactivar un criterio hace que deje de descartar
# ---------------------------------------------------------------------------

def test_desactivar_la_capacidad_hace_que_deje_de_descartar_por_ella():
    """Hay quien quiere ver TODA la red y decidir por su cuenta."""
    sin_capacidad = Configuracion.por_defecto().sin("capacidad_nudo").activos

    v = _evaluar(criterios_activos=sin_capacidad, capacidad_nudo_mw=5.0)

    assert v.decision != "descartada"


def test_desactivar_la_superficie_hace_que_deje_de_descartar_por_suelo():
    """El criterio de superficie está VACÍO en la base: quien lo sepa querrá apagarlo."""
    sin_suelo = Configuracion.por_defecto().sin("superficie_disponible").activos

    v = _evaluar(criterios_activos=sin_suelo, superficie_libre_ha=0.0)

    assert v.decision != "descartada"


def test_desactivar_las_capas_hace_que_dejen_de_descartar():
    sin_capas = Configuracion.por_defecto().sin("capas_territoriales").activos

    v = _evaluar(criterios_activos=sin_capas, bloqueantes_encontrados=("Red Natura",))

    assert v.decision != "descartada"


def test_desactivar_la_distancia_hace_que_deje_de_descartar():
    sin_distancia = Configuracion.por_defecto().sin("distancia_al_nudo").activos

    v = _evaluar(criterios_activos=sin_distancia, distancia_nudo_m=999_000.0)

    assert v.decision != "descartada"


# ---------------------------------------------------------------------------
# Lo que NO puede pasar: que el veredicto mienta por omisión
# ---------------------------------------------------------------------------

def test_un_viable_con_criterios_apagados_lo_dice_en_su_motivo():
    """Sin esto, dos «viables» distintos parecerían el mismo resultado."""
    sin_suelo = Configuracion.por_defecto().sin("superficie_disponible").activos

    v = _evaluar(criterios_activos=sin_suelo)

    motivos = " ".join(v.motivos).lower()
    assert "no se comprob" in motivos or "sin comprobar" in motivos


def test_se_nombra_el_criterio_concreto_que_no_se_miro():
    """«Faltan criterios» no sirve: hay que saber cuál, para poder valorarlo."""
    sin_suelo = Configuracion.por_defecto().sin("superficie_disponible").activos

    v = _evaluar(criterios_activos=sin_suelo)

    assert any("superficie" in m.lower() for m in v.motivos)


def test_con_todo_activo_no_se_ensucia_el_motivo():
    """Quien lo comprueba todo no debe leer avisos que no le corresponden.

    Se activan explícitamente los cuatro que descartan, porque «por defecto» ya no
    significa «todo»: superficie_disponible quedó fuera al comprobarse que su tabla está
    vacía, y un criterio sin datos no filtra, arrasa.
    """
    todos = frozenset({
        "capacidad_nudo", "capas_territoriales",
        "superficie_disponible", "distancia_al_nudo",
    })

    v = _evaluar(criterios_activos=todos)

    motivos = " ".join(v.motivos).lower()
    assert "no se comprob" not in motivos


def test_el_motor_de_fabrica_avisa_de_lo_que_no_puede_mirar():
    """La configuración por defecto deja fuera lo que no tiene datos, y lo dice."""
    v = _evaluar(criterios_activos=Configuracion.por_defecto().activos)

    assert any("superficie" in m.lower() for m in v.motivos)


def test_un_descarte_sigue_siendo_un_descarte_sin_avisos_de_relleno():
    """Si algo lo mata, el motivo es la muerte, no lo que se dejó de mirar."""
    sin_suelo = Configuracion.por_defecto().sin("superficie_disponible").activos

    v = _evaluar(criterios_activos=sin_suelo, capacidad_nudo_mw=5.0)

    assert v.decision == "descartada"
    assert "capacidad" in " ".join(v.motivos).lower()


# ---------------------------------------------------------------------------
# El caso extremo
# ---------------------------------------------------------------------------

def test_sin_ningun_criterio_activo_todo_sale_viable_pero_avisado():
    """Es legítimo para explorar, pero no puede parecer una búsqueda filtrada."""
    v = _evaluar(criterios_activos=frozenset(), capacidad_nudo_mw=1.0,
                 superficie_libre_ha=0.0, distancia_nudo_m=999_000.0)

    assert v.decision != "descartada"
    assert "no se comprob" in " ".join(v.motivos).lower()


def test_desactivar_no_afecta_a_lo_que_impide_decidir():
    """Que no se pudieran consultar las capas es otra cosa: no se apaga con un flag."""
    sin_capas = Configuracion.por_defecto().sin("capas_territoriales").activos

    v = _evaluar(criterios_activos=sin_capas, bloqueantes_comprobados=False)

    assert v.decision == "sin_determinar"


# ---------------------------------------------------------------------------
# De punta a punta: la configuración llegando al filtro
# ---------------------------------------------------------------------------

def _candidato(**kw):
    from grid_core.motor.filtro import Candidato
    base = dict(
        id="N1", nombre="Nudo", provincia="Soria", ambito="rdt",
        capacidad_mw=5.0, superficie_libre_ha=200.0, distancia_nudo_m=500.0,
        bloqueantes_comprobados=True, tension_kv=45.0,
    )
    base.update(kw)
    return Candidato(**base)


def test_el_filtro_obedece_a_la_configuracion():
    from grid_core.motor.filtro import filtrar
    from grid_core.motor.parametros import Parametros

    sin_capacidad = Configuracion.por_defecto().sin("capacidad_nudo")

    con = filtrar([_candidato()], 20.0, Parametros.base("FV"))
    sin = filtrar([_candidato()], 20.0, Parametros.base("FV"),
                  configuracion=sin_capacidad)

    assert con.resumen()["descartados"] == 1
    assert sin.resumen()["descartados"] == 0


def test_sin_configuracion_el_filtro_no_cambia():
    """Quien ya lo usaba no debe notar nada."""
    from grid_core.motor.filtro import filtrar
    from grid_core.motor.parametros import Parametros

    r = filtrar([_candidato()], 20.0, Parametros.base("FV"))

    assert r.resumen()["descartados"] == 1


# ---------------------------------------------------------------------------
# Un valor aportado por el usuario sustituye al dato que falta
# ---------------------------------------------------------------------------

def test_el_valor_aportado_sustituye_al_dato_ausente():
    """La superficie no está cargada, pero el promotor sabe cuánta tiene.

    Sin esto, un criterio activo y sin datos no filtraría nada y el motor perdería la
    función para la que existe. Con esto, sigue discriminando: con la hipótesis del
    usuario, y diciéndolo.
    """
    from grid_core.motor.filtro import filtrar
    from grid_core.motor.parametros import Parametros

    # El candidato viene sin superficie (0 ha), como está hoy la base.
    candidato = _candidato(capacidad_mw=100.0, superficie_libre_ha=0.0)

    sin_aportar = filtrar([candidato], 20.0, Parametros.base("FV"),
                          configuracion=Configuracion.por_defecto())
    aportando = filtrar([candidato], 20.0, Parametros.base("FV"),
                        configuracion=Configuracion.por_defecto()
                        .aportando("superficie_disponible", 500.0))

    # Sin aportar, el criterio está apagado y no descarta. Aportando 500 ha, tampoco:
    # pero ahora es porque hay superficie de sobra, no porque no se mire.
    assert sin_aportar.resumen()["descartados"] == 0
    assert aportando.resumen()["descartados"] == 0


def test_un_valor_aportado_insuficiente_si_descarta():
    """Aportar un dato es aportarlo de verdad: si no llega, el proyecto no cabe."""
    from grid_core.motor.filtro import filtrar
    from grid_core.motor.parametros import Parametros

    candidato = _candidato(capacidad_mw=100.0, superficie_libre_ha=0.0)

    r = filtrar([candidato], 20.0, Parametros.base("FV"),
                configuracion=Configuracion.por_defecto()
                .aportando("superficie_disponible", 1.0))

    assert r.resumen()["descartados"] == 1
    assert "suelo" in " ".join(r.descartados[0].veredicto.motivos).lower()
