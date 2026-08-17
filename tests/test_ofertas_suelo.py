"""Parcelas en venta o alquiler, vengan de donde vengan.

El sistema ya sabe todo lo demás de un trozo de suelo: dónde está, cuánto mide, qué
clasificación tiene, qué afecciones le tocan y a qué distancia queda del nudo. Lo único
que le falta es si está disponible y a qué precio, y eso solo lo sabe quien la vende.

Este módulo es agnóstico del proveedor a propósito: da igual que el dato llegue de una API
con credenciales, de un CSV que pase un broker o de una hoja que rellene el propio
usuario. Todos entran por la misma puerta, con su origen anotado, y el motor no se entera
de la diferencia.
"""

import pytest

from grid_core.catastro.ofertas import (
    OfertaSuelo,
    Proveedor,
    coste_del_suelo,
    normalizar_oferta,
)


def test_una_oferta_necesita_saber_de_donde_viene():
    """Sin origen no se puede actualizar, ni contrastar, ni defender ante un cliente."""
    with pytest.raises(ValueError, match="origen"):
        OfertaSuelo(referencia_catastral="X", importe_eur=100_000, regimen="compra", origen="")


def test_el_regimen_distingue_compra_de_arrendamiento():
    """No es lo mismo pagar 100.000 una vez que 100.000 al año."""
    compra = OfertaSuelo("X", 100_000, "compra", origen="broker")
    renta = OfertaSuelo("X", 100_000, "arrendamiento", origen="broker")

    assert compra.regimen != renta.regimen


def test_un_regimen_inventado_se_rechaza():
    with pytest.raises(ValueError, match="régimen|regimen"):
        OfertaSuelo("X", 100_000, "permuta_con_vacas", origen="broker")


def test_el_coste_de_compra_es_el_importe():
    oferta = OfertaSuelo("X", 250_000, "compra", origen="broker")

    assert coste_del_suelo(oferta, anios=25) == pytest.approx(250_000)


def test_el_arrendamiento_se_acumula_a_los_anios_del_proyecto():
    """Una renta barata puede salir más cara que comprar en un proyecto de 25 años."""
    oferta = OfertaSuelo("X", 12_000, "arrendamiento", origen="broker")

    assert coste_del_suelo(oferta, anios=25) == pytest.approx(300_000)


def test_normalizar_acepta_lo_que_traiga_cada_proveedor():
    """Cada fuente llama a las cosas a su manera; el motor solo entiende una."""
    crudo = {"refCatastral": "46216A00109001", "precio": 180000, "operacion": "venta"}
    mapeo = {"referencia_catastral": "refCatastral", "importe_eur": "precio", "regimen": "operacion"}

    oferta = normalizar_oferta(crudo, mapeo, origen="proveedor X", equivalencias={"venta": "compra"})

    assert oferta.referencia_catastral == "46216A00109001"
    assert oferta.regimen == "compra"


def test_una_oferta_sin_referencia_catastral_no_se_puede_ubicar():
    """Es la llave que la enlaza con todo lo demás que sabemos del suelo."""
    with pytest.raises(ValueError, match="catastral"):
        OfertaSuelo("", 100_000, "compra", origen="broker")


def test_un_proveedor_declara_si_tiene_permiso():
    """Lo que impide que entre dato de una fuente cuyo uso no está autorizado."""
    autorizado = Proveedor(nombre="Broker X", tipo="acuerdo", autorizado=True)
    sin_permiso = Proveedor(nombre="Portal Y", tipo="scraping", autorizado=False)

    assert autorizado.puede_usarse()
    assert not sin_permiso.puede_usarse()
