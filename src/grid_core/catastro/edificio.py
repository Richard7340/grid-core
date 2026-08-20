"""Edificios de Catastro: la capa que desbloquea la superficie implantable.

Es el dato que le faltaba al motor para discriminar de verdad. Con la configuración de
fábrica, el criterio de superficie estaba apagado porque su tabla estaba vacía, y eso deja
la decisión más importante fuera del filtro. Esto lo llena.

Y resuelve dos capas de una sola descarga: agrupando las huellas de uso industrial salen
los polígonos empresariales, y el área de esas mismas huellas es la cubierta aprovechable.

**El error que hay que evitar a toda costa está en el área.** Catastro publica
`officialArea`, que es la superficie CONSTRUIDA TOTAL del edificio: en una nave de dos
plantas es el doble de lo que ve el sol. La cubierta es el área del POLÍGONO. Confundirlas
duplicaría la potencia instalable de media España, y el error saldría con aspecto de dato
oficial.

Un aviso más: Catastro publica las coordenadas en proyección métrica (25829, 25830 o 25831
según el huso), y ahí el área sale en metros directamente. Calcularla sobre grados daría un
número sin sentido físico.
"""

import re
from dataclasses import dataclass

NS = {
    "gml": "http://www.opengis.net/gml/3.2",
    "bu": "http://inspire.jrc.ec.europa.eu/schemas/bu-ext2d/2.0",
}

USO_INDUSTRIAL = "3_industrial"


@dataclass
class Parte:
    """Una parte de la huella: su anillo exterior y los huecos que tiene dentro.

    Un edificio de Catastro casi nunca es un rectángulo limpio. Puede venir partido en
    varios cuerpos disjuntos (medido en la muestra real: hasta 42 en una sola referencia)
    y puede tener patios de luces. Las dos cosas cuentan, pero en sentidos OPUESTOS: las
    partes suman superficie y los patios la restan.
    """

    # Anillo exterior en coordenadas del sistema declarado, ya en pares (x, y).
    exterior: list
    # Huecos interiores (patios). Por un patio no entra sol ni cabe un panel.
    interiores: list


@dataclass
class Edificio:
    """Un edificio tal como lo publica Catastro, sin interpretar."""

    referencia: str
    uso: str | None
    # None cuando Catastro no la publica. No se sustituye por cero: son cosas distintas,
    # una es «no lo dice» y la otra «no tiene».
    superficie_construida_m2: float | None
    # TODAS las partes de la huella. Era un solo anillo y se quedaba con el primero, que
    # es el bug que perdía hasta la mitad de la superficie de una nave.
    contorno: list
    srs: str


def _texto(elemento, etiqueta: str) -> str | None:
    hijo = elemento.find(f"bu:{etiqueta}", NS)
    return hijo.text.strip() if hijo is not None and hijo.text else None


def _superficie_construida(edificio) -> float | None:
    """La superficie CONSTRUIDA que declara Catastro, no la cubierta.

    Se busca expresamente la referencia `grossFloorArea`: si algún día publican otra
    magnitud bajo la misma etiqueta, es mejor devolver None que un número que significa
    otra cosa.
    """
    # La etiqueta real es OfficialArea, no OfficialAreaValue: el primer parser se escribió
    # contra un GML inventado y pasaba los tests mientras fallaba con Catastro.
    for valor in edificio.iter(f"{{{NS['bu']}}}OfficialArea"):
        referencia = valor.find("bu:officialAreaReference", NS)
        if referencia is None or referencia.text != "grossFloorArea":
            continue
        medida = valor.find("bu:value", NS)
        if medida is not None and medida.text:
            return float(medida.text)
    return None


def _pares(anillo) -> list:
    """Los puntos de un anillo, en pares (x, y). Vacío si no trae coordenadas."""
    lista = anillo.find(f".//{{{NS['gml']}}}posList")
    if lista is None or not lista.text:
        return []
    numeros = [float(n) for n in lista.text.split()]
    return list(zip(numeros[0::2], numeros[1::2]))


def _contorno(edificio) -> tuple:
    """TODAS las partes de la huella, y el sistema en el que vienen expresadas.

    Aquí estaba el error que costaba superficie de verdad. Catastro publica la huella como
    una `Surface` con VARIOS `PolygonPatch` (o como un `MultiSurface` con varios miembros):
    una nave con dos naves anexas son tres partes. El parser anterior hacía `next()` sobre
    el primer `posList` y tiraba el resto, así que devolvía una sola. Contrastado contra el
    WFS oficial: en una referencia de dos partes se perdía el 48% de la cubierta.

    Y el `interior` no es una parte más: es un patio. Sumarlo INVENTA superficie donde hay
    un agujero, que es el mismo error al revés y el que pasaba inadvertido porque abulta.

    El sistema se busca en varios sitios porque Catastro lo declara en el Envelope del
    boundedBy y también en la Surface. Sin él no se sabe si el área sale en metros o en
    grados, y esa diferencia convierte el dato en basura sin que se note.
    """
    srs = ""
    for etiqueta in ("Surface", "MultiSurface", "Envelope"):
        elemento = next((e for e in edificio.iter(f"{{{NS['gml']}}}{etiqueta}")), None)
        if elemento is not None and elemento.get("srsName"):
            srs = elemento.get("srsName")
            break

    # `PolygonPatch` es la forma que usa Catastro. Se admite `Polygon` para GML que lo
    # traiga suelto, pero solo si no hay patches: los dos a la vez contarían dos veces la
    # misma superficie.
    caras = list(edificio.iter(f"{{{NS['gml']}}}PolygonPatch"))
    if not caras:
        caras = list(edificio.iter(f"{{{NS['gml']}}}Polygon"))

    partes = []
    for cara in caras:
        exterior = cara.find(f"{{{NS['gml']}}}exterior")
        if exterior is None:
            continue
        puntos = _pares(exterior)
        if len(puntos) < 3:
            continue
        interiores = [
            hueco for hueco in (_pares(i) for i in cara.findall(f"{{{NS['gml']}}}interior"))
            if len(hueco) >= 3
        ]
        partes.append(Parte(exterior=puntos, interiores=interiores))
    return partes, srs


def leer_edificios_gml(gml: str) -> list:
    """Los edificios de un GML de Catastro, sin filtrar."""
    import xml.etree.ElementTree as ET

    raiz = ET.fromstring(gml)
    salida = []
    for edificio in raiz.iter(f"{{{NS['bu']}}}Building"):
        contorno, srs = _contorno(edificio)
        salida.append(Edificio(
            referencia=edificio.get(f"{{{NS['gml']}}}id", ""),
            uso=_texto(edificio, "currentUse"),
            superficie_construida_m2=_superficie_construida(edificio),
            contorno=contorno,
            srs=srs,
        ))
    return salida


def solo_industriales(edificios: list) -> list:
    """El filtro que da a la vez los polígonos empresariales y la cubierta aprovechable."""
    return [e for e in edificios if e.uso == USO_INDUSTRIAL]


def _area_del_anillo(puntos: list) -> float:
    """El área que encierra un anillo, por la fórmula de Gauss.

    Como Catastro publica en proyección métrica, el resultado sale en metros cuadrados sin
    conversión. Se toma el valor absoluto: el sentido de giro del anillo dice si es
    exterior o hueco, pero eso ya lo sabemos por la etiqueta del GML, no hay que deducirlo.
    """
    if len(puntos) < 3:
        return 0.0
    # El anillo suele venir cerrado (primer punto repetido al final); si no lo está, se
    # cierra aquí, porque la fórmula lo necesita.
    if puntos[0] != puntos[-1]:
        puntos = puntos + [puntos[0]]
    doble = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]))
    return abs(doble) / 2.0


def area_de_cubierta_m2(edificio: Edificio) -> float:
    """La superficie que ve el sol: el área del polígono, NO la construida.

    Suma TODAS las partes de la huella y RESTA los patios interiores. Las dos mitades de
    esta frase corrigen errores medidos contra el Catastro oficial y de signo contrario:
    quedarse con la primera parte perdía hasta un 48% de una nave real, y contar los patios
    como superficie útil inventaba hasta un 6,9% en un bloque con ocho patios de luces.
    """
    total = 0.0
    for parte in edificio.contorno:
        total += _area_del_anillo(parte.exterior)
        total -= sum(_area_del_anillo(hueco) for hueco in parte.interiores)
    return total


def plantas_estimadas(edificio: Edificio) -> float | None:
    """Cuántas plantas tiene, estimadas dividiendo lo construido entre la huella.

    Catastro publica `numberOfFloorsAboveGround` siempre vacío, así que no hay dato
    directo. Se devuelve None cuando falta la superficie construida: poner 1 por defecto
    sería inventar, y ese 1 acabaría en un cálculo de potencia instalable.
    """
    if edificio.superficie_construida_m2 is None:
        return None
    cubierta = area_de_cubierta_m2(edificio)
    if cubierta <= 0:
        return None
    return edificio.superficie_construida_m2 / cubierta


def es_valido_para_implantar(edificio: Edificio, minimo_m2: float = 500.0) -> bool:
    """Si la cubierta da para algo. Un edificio diminuto no es una oportunidad."""
    return area_de_cubierta_m2(edificio) >= minimo_m2
