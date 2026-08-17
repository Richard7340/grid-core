"""Normativa autonómica: la que de verdad aplica a la mayoría de proyectos.

Por debajo de 50 MW y sin conectar a transporte, quien autoriza es la comunidad autónoma,
con su propia ley, sus plazos y sus entregables. Un sistema que solo conozca la normativa
estatal se queda corto justo para el tamaño de proyecto más frecuente.

Y lo que este módulo tiene que hacer bien es **decir de qué comunidades sabe y de cuáles
no**. Aplicar los plazos genéricos del Estado a una comunidad cuya norma no conocemos, sin
avisar, sería dar una fecha inventada a alguien que va a planificar con ella.
"""

import pytest

from grid_core.tramitacion.autonomica import (
    NORMATIVA_AUTONOMICA,
    competencia_autonomica,
    cobertura_normativa,
    plazos_de,
)


def test_por_debajo_del_umbral_manda_la_comunidad():
    assert competencia_autonomica(potencia_mw=30, tension_kv=45) is True


def test_por_encima_de_cincuenta_mega_manda_el_estado():
    assert competencia_autonomica(potencia_mw=80, tension_kv=132) is False


def test_conectar_a_transporte_lleva_al_estado_aunque_sea_pequeno():
    """Un proyecto de 10 MW enganchado a 220 kV es competencia estatal."""
    assert competencia_autonomica(potencia_mw=10, tension_kv=220) is False


def test_de_una_comunidad_sin_normativa_cargada_se_dice_que_no_se_sabe():
    """Lo peligroso sería devolver los plazos genéricos como si fueran los suyos."""
    resultado = plazos_de("Cantabria", "FV", potencia_mw=30)

    assert resultado["origen"] == "sin_normativa_cargada"
    assert resultado["plazo_meses"] is None
    assert resultado["aviso"]


def test_el_sistema_sabe_de_cuantas_comunidades_tiene_normativa():
    cobertura = cobertura_normativa()

    assert "con_normativa" in cobertura
    assert "sin_normativa" in cobertura
    assert len(cobertura["con_normativa"]) + len(cobertura["sin_normativa"]) == 17


def test_toda_norma_autonomica_cargada_lleva_su_boletin():
    """Igual que la estatal: sin referencia, un requisito es una opinión."""
    for comunidad, ficha in NORMATIVA_AUTONOMICA.items():
        for norma in ficha.get("normas", []):
            assert norma.get("boletin"), f"{comunidad}: norma sin boletín"
            assert norma.get("titulo")


def test_una_comunidad_desconocida_no_se_confunde_con_una_sin_datos():
    with pytest.raises(KeyError):
        plazos_de("Baviera", "FV", potencia_mw=30)


def test_toda_norma_declara_su_nivel_de_verificacion():
    """No es lo mismo haber leído el boletín que haber leído una ficha oficial que lo cita.
    Confundirlos sería vender como comprobado algo que no lo está."""
    from grid_core.tramitacion.autonomica import NIVELES_VERIFICACION

    for comunidad, ficha in NORMATIVA_AUTONOMICA.items():
        for norma in ficha.get("normas", []):
            assert norma.get("verificacion") in NIVELES_VERIFICACION, (
                f"{comunidad}: {norma.get('titulo', '?')} sin nivel de verificación"
            )


def test_un_plazo_no_verificado_en_boletin_se_marca_como_tal():
    """Los plazos de Aragón salen de su ficha de trámite oficial, no del texto del BOA."""
    resultado = plazos_de("Aragón", "FV", potencia_mw=30)

    if resultado["origen"] != "sin_normativa_cargada":
        assert resultado.get("verificacion")
        assert resultado.get("aviso") or resultado["verificacion"] == "texto_boletin"
