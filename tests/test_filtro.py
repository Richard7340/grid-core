"""El filtro de oportunidades: de todos los nudos, los que cumplen tus criterios.

Es lo que verá el usuario en el mapa. Coge la red entera, aplica sus parámetros y devuelve
los nudos que pasan, cada uno con su veredicto y su motivo.

Dos cosas que hace a propósito:

- **Separa lo descartado de lo no comprobable.** Un nudo que no cumple es un no; un nudo
  cuyas capas no se pudieron consultar es un "no lo sé", y esos no se tiran a la basura:
  se muestran aparte, porque pueden ser buenos.
- **Arrastra los supuestos usados.** El resultado sabe si se calculó con los valores del
  sistema o con los del usuario.
"""

import pytest

from grid_core.motor.filtro import Candidato, filtrar
from grid_core.motor.parametros import Parametros


def _candidato(**cambios) -> Candidato:
    base = dict(
        id="SET1", nombre="ALGO", provincia="Teruel", ambito="Aragón",
        capacidad_mw=50.0, superficie_libre_ha=40.0, distancia_nudo_m=1500,
        bloqueantes_comprobados=True, bloqueantes_encontrados=(), tension_kv=132.0,
    )
    base.update(cambios)
    return Candidato(**base)


PARAMS = Parametros.base("BESS")


def test_devuelve_los_que_cumplen():
    resultado = filtrar([_candidato()], potencia_mw=20.0, parametros=PARAMS)

    assert len(resultado.viables) == 1
    assert resultado.viables[0].veredicto.decision in ("viable", "viable_tecnicamente")


def test_los_que_no_cumplen_van_aparte_con_su_motivo():
    sin_capacidad = _candidato(id="SET2", capacidad_mw=5.0)

    resultado = filtrar([sin_capacidad], potencia_mw=20.0, parametros=PARAMS)

    assert not resultado.viables
    assert resultado.descartados[0].veredicto.motivos


def test_lo_no_comprobable_no_se_tira_a_la_basura():
    """Un nudo cuyas capas no respondieron puede ser bueno: se muestra aparte."""
    dudoso = _candidato(id="SET3", bloqueantes_comprobados=False)

    resultado = filtrar([dudoso], potencia_mw=20.0, parametros=PARAMS)

    assert not resultado.viables
    assert not resultado.descartados
    assert len(resultado.sin_determinar) == 1


def test_cambiar_los_parametros_cambia_el_resultado():
    """Es lo que hace el usuario desde la web: aprieta el criterio y quedan menos."""
    justo = _candidato(superficie_libre_ha=6.6)   # 20 MW de BESS con la holgura base

    con_base = filtrar([justo], 20.0, PARAMS)
    exigente = filtrar([justo], 20.0, PARAMS.con(holgura_suelo=3.0))

    assert con_base.viables and not exigente.viables


def test_el_resultado_arrastra_los_supuestos_usados():
    resultado = filtrar([_candidato()], 20.0, PARAMS.con(tir_minima=0.15))

    assert "tir_minima" in resultado.supuestos


def test_se_ordenan_por_capacidad_para_ver_primero_lo_grande():
    pequeno = _candidato(id="A", capacidad_mw=25.0)
    grande = _candidato(id="B", capacidad_mw=90.0)

    resultado = filtrar([pequeno, grande], 20.0, PARAMS)

    assert [c.candidato.id for c in resultado.viables] == ["B", "A"]


def test_el_resumen_cuenta_las_cuatro_categorias():
    resultado = filtrar(
        [_candidato(), _candidato(id="X", capacidad_mw=1.0),
         _candidato(id="Y", bloqueantes_comprobados=False)],
        20.0, PARAMS,
    )

    assert resultado.resumen() == {
        "viables": 1, "marginales": 0, "descartados": 1, "sin_determinar": 1,
        # Estos candidatos no llevan comunidad, así que no hay dictamen que alertar.
        "con_alertas_juridicas": 0,
    }


def test_los_marginales_no_se_cuentan_como_viables():
    """Un marginal no es un no, pero tampoco un sí: mezclarlos hacía que subir la TIR
    mínima no cambiara el resumen y pareciera que el filtro no hacía nada."""
    resultado = filtrar(
        [_candidato()], potencia_mw=20.0, parametros=PARAMS,
        tir_por_candidato={"SET1": 0.02},
    )

    assert resultado.resumen()["viables"] == 0
    assert resultado.resumen()["marginales"] == 1


def test_los_marginales_se_devuelven_aparte_para_poder_verlos():
    resultado = filtrar([_candidato()], 20.0, PARAMS, tir_por_candidato={"SET1": 0.02})

    assert len(resultado.marginales) == 1
    assert "marginal" in resultado.marginales[0].veredicto.decision
