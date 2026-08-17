"""El catálogo normativo: de dónde sale cada requisito que exige el sistema.

Un requisito sin norma detrás es una opinión. Y en un sistema que va a decirle a alguien
qué tiene que presentar y cuánto va a tardar, cada exigencia tiene que poder rastrearse
hasta su artículo y su BOE.

Además, la regulación del sector cambia. Tener las normas catalogadas con su vigencia
permite que, cuando salga una modificación, se vea exactamente qué requisitos toca y no
haya que revisar el sistema entero a mano.
"""

import pytest

from grid_core.tramitacion.normativa import (
    NORMAS,
    Norma,
    norma_de,
    requisitos_con_fuente,
    url_boe,
)


def test_toda_norma_tiene_su_identificador_del_boe():
    """Verificados uno a uno contra el BOE, no citados de memoria."""
    for clave, norma in NORMAS.items():
        assert norma.boe_id.startswith("BOE-"), f"{clave} sin identificador"


def test_toda_norma_dice_su_titulo_completo():
    for norma in NORMAS.values():
        assert len(norma.titulo) > 20


def test_se_puede_llegar_al_texto_oficial():
    """Para que quien lo lea pueda comprobarlo, no fiarse."""
    enlace = url_boe(NORMAS["rdl_23_2020"])

    assert "boe.es" in enlace and "BOE-A-2020-6621" in enlace


def test_estan_las_normas_troncales_del_sector():
    for clave in ("ley_24_2013", "rd_1955_2000", "rd_1183_2020", "rdl_23_2020", "ley_21_2013"):
        assert clave in NORMAS


def test_cada_requisito_apunta_a_su_norma():
    requisitos = requisitos_con_fuente("FV", potencia_mw=100, tension_kv=220)

    for requisito in requisitos:
        assert requisito["norma"], f"{requisito['requisito']} no dice de dónde sale"


def test_la_evaluacion_ambiental_cita_la_ley_que_la_exige():
    requisitos = requisitos_con_fuente("FV", potencia_mw=100, tension_kv=220)

    ambiental = [r for r in requisitos if "ambiental" in r["requisito"].lower()]
    assert ambiental
    assert any("21/2013" in r["norma"] for r in ambiental)


def test_el_aval_cita_la_norma_de_acceso():
    requisitos = requisitos_con_fuente("BESS", potencia_mw=10, tension_kv=45)

    aval = [r for r in requisitos if "aval" in r["requisito"].lower() or "garantía" in r["requisito"].lower()]
    assert aval
    assert any("1183/2020" in r["norma"] or "1955/2000" in r["norma"] for r in aval)


def test_una_norma_derogada_se_marca_como_tal():
    """Si algo se deroga, sus requisitos dejan de aplicar pero el rastro se conserva."""
    derogada = Norma(
        clave="x", titulo="Norma de prueba derogada", boe_id="BOE-A-2000-1",
        fecha="2000-01-01", vigente=False, sustituida_por="ley_24_2013",
    )

    assert not derogada.vigente
    assert derogada.sustituida_por


def test_norma_de_devuelve_la_ficha_completa():
    norma = norma_de("rdl_23_2020")

    assert "23/2020" in norma.titulo
    assert norma.vigente


def test_una_norma_inventada_no_se_devuelve():
    with pytest.raises(KeyError):
        norma_de("ley_de_murphy")
