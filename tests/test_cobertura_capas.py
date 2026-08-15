"""Qué capa se consulta para un tema en un sitio concreto, y de dónde sale.

Ninguna comunidad publica todo. Siete no tienen capa propia de inundabilidad y remiten
al SNCZI del ministerio; Canarias no tiene vías pecuarias porque son competencia de los
cabildos. Sin una cadena de respaldo, esas zonas saldrían "sin afección" por no tener
fuente, que es la mentira más cara de una prefactibilidad.

La regla: manda la autonómica, porque es la que aplica la administración que autoriza;
si no la hay, se cae a la nacional; y si no hay ninguna, se dice que no hay fuente.
"""

from grid_core.capas.catalogo import Entrada
from grid_core.capas.cobertura import Consulta, resolver


def _servicio(id, ambito, capas, estado="vivo") -> Entrada:
    return Entrada(
        id=id, organismo="—", ambito=ambito, tema="—", severidad="bloqueante",
        url=f"https://ejemplo.test/{id}", protocolo="WMS", estado=estado,
        capas=[{"nombre": n, "titulo": t, "temas": temas} for n, t, temas in capas],
    )


CATALOGO = [
    _servicio("cantabria_riesgos", "Cantabria",
              [("51", "ARPSIs de Cantabria", ["zonas_inundables"])]),
    _servicio("idee_snczi", "nacional",
              [("NZ.Flood.FluvialT100", "Fluvial T=100", ["zonas_inundables"])]),
    _servicio("iepnb_vias_pecuarias", "nacional",
              [("rgvp_2024", "Red General de Vías Pecuarias", ["vias_pecuarias"])]),
    _servicio("roto_galicia", "Galicia",
              [("x", "Inundables de Galicia", ["zonas_inundables"])], estado="error"),
]


def test_manda_la_capa_autonomica_cuando_existe():
    """Es la que usa quien autoriza el proyecto."""
    consulta = resolver(CATALOGO, "zonas_inundables", "Cantabria")

    assert consulta.servicio == "cantabria_riesgos"
    assert consulta.origen == "autonomico"


def test_cae_a_la_nacional_cuando_la_comunidad_no_publica():
    """Extremadura no tiene capa propia de inundabilidad: la cubre el SNCZI."""
    consulta = resolver(CATALOGO, "zonas_inundables", "Extremadura")

    assert consulta.servicio == "idee_snczi"
    assert consulta.origen == "nacional"


def test_un_servicio_caido_no_vale_como_cobertura():
    """Galicia tiene capa catalogada, pero su servicio no responde: se cae a la nacional
    en vez de dar el tema por cubierto."""
    consulta = resolver(CATALOGO, "zonas_inundables", "Galicia")

    assert consulta.servicio == "idee_snczi"
    assert consulta.origen == "nacional"


def test_si_no_hay_ninguna_fuente_se_dice_claramente():
    """Callarlo llevaría a dar por limpio lo que no se ha mirado."""
    consulta = resolver(CATALOGO, "gasoductos", "Aragón")

    assert consulta.servicio is None
    assert consulta.origen == "sin_fuente"
    assert consulta.capa is None


def test_la_consulta_dice_que_capa_concreta_hay_que_pedir():
    consulta = resolver(CATALOGO, "zonas_inundables", "Cantabria")

    assert consulta.capa == "51"
    assert consulta.titulo == "ARPSIs de Cantabria"
    assert consulta.url == "https://ejemplo.test/cantabria_riesgos"


def test_una_comunidad_sin_capa_propia_usa_la_nacional_de_vias_pecuarias():
    """Canarias: las vías pecuarias son competencia de los cabildos, no de la CCAA."""
    consulta = resolver(CATALOGO, "vias_pecuarias", "Canarias")

    assert consulta.origen == "nacional"
    assert consulta.servicio == "iepnb_vias_pecuarias"


def test_se_puede_pedir_el_cuadro_de_cobertura_completo():
    """Para poder mirar de un vistazo qué falta y dónde."""
    from grid_core.capas.cobertura import cuadro

    resultado = cuadro(CATALOGO, ["zonas_inundables"], ["Cantabria", "Extremadura"])

    assert resultado["zonas_inundables"]["Cantabria"].origen == "autonomico"
    assert resultado["zonas_inundables"]["Extremadura"].origen == "nacional"


def test_una_consulta_sin_fuente_se_distingue_de_una_resuelta():
    sin = Consulta(tema="gasoductos", ambito="Aragón")

    assert sin.hay_fuente is False
    assert resolver(CATALOGO, "zonas_inundables", "Cantabria").hay_fuente is True


def test_el_sistema_sabe_decir_lo_que_le_falta():
    """Escribir los huecos a mano en un documento envejece; preguntárselo al catálogo, no.
    Y hace falta saberlo para que el informe declare lo que no se pudo comprobar."""
    from grid_core.capas.cobertura import huecos

    faltan = huecos(CATALOGO, ["zonas_inundables", "gasoductos"], ["Cantabria", "Aragón"])

    assert ("gasoductos", "Cantabria") in faltan
    assert ("gasoductos", "Aragón") in faltan
    assert ("zonas_inundables", "Cantabria") not in faltan


def test_los_huecos_salen_ordenados_para_poder_leerlos():
    from grid_core.capas.cobertura import huecos

    faltan = huecos(CATALOGO, ["gasoductos"], ["Murcia", "Aragón"])

    assert faltan == [("gasoductos", "Aragón"), ("gasoductos", "Murcia")]
