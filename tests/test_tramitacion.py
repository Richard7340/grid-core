"""Los hitos administrativos: qué hay que entregar, cuándo, y qué caduca.

Un permiso de acceso no dura para siempre. El RDL 23/2020 fijó hitos con fecha, y un nudo
cuya capacidad caduca en dieciocho meses no vale lo mismo que uno recién otorgado, aunque
publiquen los mismos MW. Eso no lo dice ninguna capa ni ningún precio: lo sabe quien ha
tramitado.

Y el camino no es igual para todos. Una planta pequeña en suelo urbano no pasa por lo
mismo que un parque de 200 MW con línea de evacuación propia, y el hidrógeno añade
seguridad industrial que la fotovoltaica no tiene.
"""

import pytest

from grid_core.tramitacion.hitos import (
    RUTA_ADMINISTRATIVA,
    competencia_de,
    entregables_de,
    meses_estimados,
)


def test_cada_tecnologia_tiene_su_ruta():
    for tecnologia in ("FV", "EOL", "BESS", "DC", "H2"):
        assert RUTA_ADMINISTRATIVA.get(tecnologia), f"{tecnologia} no tiene ruta definida"


def test_la_competencia_depende_de_la_potencia_y_de_la_red():
    """Estatal si se conecta a transporte o supera el umbral; autonómica si no."""
    assert competencia_de(potencia_mw=10, tension_kv=45) == "autonomica"
    assert competencia_de(potencia_mw=60, tension_kv=132) == "estatal"
    assert competencia_de(potencia_mw=10, tension_kv=220) == "estatal"


def test_un_parque_grande_tarda_mas_que_uno_pequeno():
    pequeno = meses_estimados("FV", potencia_mw=5, tension_kv=20)
    grande = meses_estimados("FV", potencia_mw=150, tension_kv=220)

    assert grande > pequeno


def test_la_linea_de_evacuacion_alarga_los_plazos():
    """Una línea propia añade su propia tramitación, con sus expropiaciones."""
    sin_linea = meses_estimados("FV", 50, 132, km_linea=0.5)
    con_linea = meses_estimados("FV", 50, 132, km_linea=15)

    assert con_linea > sin_linea


def test_el_hidrogeno_pide_cosas_que_la_fotovoltaica_no():
    """Seguridad industrial y ATEX, que la FV no tiene."""
    entregables_fv = entregables_de("FV", 50, 132)
    entregables_h2 = entregables_de("H2", 50, 132)

    assert len(entregables_h2) > len(entregables_fv)
    assert any("seguridad" in e.lower() for e in entregables_h2)


def test_toda_ruta_incluye_el_permiso_de_acceso_y_conexion():
    """Es el primero y el que condiciona todo lo demás."""
    for tecnologia in RUTA_ADMINISTRATIVA:
        entregables = entregables_de(tecnologia, 50, 132)
        assert any("acceso" in e.lower() for e in entregables)


def test_los_proyectos_grandes_necesitan_evaluacion_ambiental():
    """Por encima del umbral, la declaración de impacto es obligatoria y marca el plazo."""
    grande = entregables_de("FV", potencia_mw=100, tension_kv=220)

    assert any("ambiental" in e.lower() or "impacto" in e.lower() for e in grande)


def test_los_plazos_se_declaran_como_estimacion_no_como_promesa():
    """Dependen de la comunidad, del ayuntamiento y de la carga de trabajo del órgano."""
    from grid_core.tramitacion.hitos import AVISO_PLAZOS

    assert "estimac" in AVISO_PLAZOS.lower()
