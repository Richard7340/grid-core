"""Qué sabe el sistema entero de un punto del mapa.

Es la consulta que hará la plataforma cada vez que alguien pinche en un sitio, y la razón
de haber metido todo en la misma base: la red, la normativa, los códigos de red y las
capas territoriales se cruzan en SQL sobre unas coordenadas.

Lo que devuelve tiene que ser honesto en dos direcciones:

- **Dice qué no se ha mirado.** Si no hay capas cargadas de esa zona, lo dice, en vez de
  presentar el silencio como si fuera un «no hay restricciones».
- **La distancia manda.** El nudo más cercano no es el mejor por ser el más cercano; se
  devuelven varios con su distancia real para que decida quien mira.
"""

import pytest

from grid_core.analisis.contexto import contexto_de

pytestmark = pytest.mark.db

# Un punto en Soria, zona de mucha capacidad de red. Se elige un sitio real para que el
# test falle si la geometría deja de cargar, no uno inventado en mitad del mar.
SORIA = (41.76, -2.47)


def test_devuelve_los_nudos_cercanos_con_su_distancia(auditoria):
    c = contexto_de(*SORIA, radio_km=60)

    assert c.nudos
    assert all(n["distancia_km"] <= 60 for n in c.nudos)


def test_los_nudos_vienen_ordenados_por_distancia():
    c = contexto_de(*SORIA, radio_km=60)

    distancias = [n["distancia_km"] for n in c.nudos]
    assert distancias == sorted(distancias)


def test_cada_nudo_trae_su_margen_y_su_tension():
    """Sin margen y tensión, el nudo no dice nada útil: uno lleno no es una opción."""
    c = contexto_de(*SORIA, radio_km=60)

    for n in c.nudos:
        assert "margen_mw" in n
        assert n["tension_kv"] is not None


def test_deduce_la_comunidad_del_nudo_mas_cercano(auditoria):
    """La normativa depende de la comunidad, así que hay que resolverla antes de nada."""
    c = contexto_de(*SORIA, radio_km=60)

    assert c.comunidad


def test_trae_el_dictamen_si_se_le_dice_que_proyecto_se_quiere_hacer(auditoria):
    c = contexto_de(*SORIA, radio_km=60, tecnologia="FV", potencia_mw=20)

    assert c.dictamen is not None
    assert c.dictamen.avisos


def test_sin_proyecto_no_hay_dictamen_pero_si_contexto(auditoria):
    """Mirar qué hay en un sitio no exige haber decidido aún qué construir."""
    c = contexto_de(*SORIA, radio_km=60)

    assert c.dictamen is None
    assert c.nudos


def test_dice_cuantas_capas_territoriales_se_han_mirado():
    """El silencio no es «no hay restricciones»: hay que saber si se miró."""
    c = contexto_de(*SORIA, radio_km=60)

    assert isinstance(c.capas_consultadas, int)


def test_avisa_cuando_ninguna_capa_toca_el_punto():
    """Son dos casos distintos y el aviso los distingue: no haber capas cargadas, o
    haberlas y que ninguna cubra esta zona. Lo que no puede pasar es que el silencio se
    lea como «no hay restricciones»."""
    c = contexto_de(*SORIA, radio_km=60)

    if c.capas_consultadas == 0:
        assert "no se ha" in c.aviso.lower() or "ninguna" in c.aviso.lower()


def test_siempre_avisa_de_que_los_nudos_no_tienen_coordenadas_propias(auditoria):
    """El mapa alcanza hoy a una parte de la red, y quien lo mira debe saberlo.

    Va a la base viva a propósito. El aviso lleva la cobertura REAL contada de la base
    (cuántos nudos tienen coordenada y a cuántos llega el enlace), y contra una base vacía
    este test comprobaría una frase escrita en el código, que es lo que se acaba de quitar
    justamente por haber envejecido sin que nadie lo notara."""
    c = contexto_de(*SORIA, radio_km=60)

    assert "coordenadas propias" in c.aviso
    assert "de 950" in c.aviso


def test_cada_nudo_dice_por_que_subestacion_se_ha_localizado():
    """La coordenada es de la subestación, no del nudo: conviene no confundirlas."""
    c = contexto_de(*SORIA, radio_km=60)

    assert all(n["localizado_por"] for n in c.nudos)


def test_un_punto_en_mitad_del_mar_no_revienta():
    """Devuelve vacío y lo dice, en vez de fallar o inventar una comunidad."""
    c = contexto_de(38.0, -20.0, radio_km=50)

    assert c.nudos == []
    assert c.comunidad is None


def test_el_radio_limita_de_verdad():
    cerca = contexto_de(*SORIA, radio_km=10)
    lejos = contexto_de(*SORIA, radio_km=100)

    assert len(cerca.nudos) <= len(lejos.nudos)


@pytest.mark.parametrize("lat,lon", [(95.0, 0.0), (0.0, 200.0)])
def test_unas_coordenadas_imposibles_revientan(lat, lon):
    """Devolver un contexto vacío ocultaría un error de quien llama."""
    with pytest.raises(ValueError):
        contexto_de(lat, lon)


def test_cada_nudo_separa_generacion_de_almacenamiento(auditoria):
    """Un nudo tiene margen distinto para generación y para almacenamiento, y hay que
    decir cuál es cuál.

    El SQL viejo no filtraba por servicio y el DISTINCT ON elegía una de las dos filas al
    azar (misma subestación, misma distancia): en un tercio de los nudos devolvía el
    margen del servicio equivocado sin avisar. Para decidir una FV, recibir el margen de
    almacenamiento es un número creíble y falso.
    """
    c = contexto_de(*SORIA, radio_km=60)
    assert c.nudos
    for n in c.nudos:
        assert "margen_generacion_mw" in n
        assert "margen_almacenamiento_mw" in n
