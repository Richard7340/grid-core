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
class Edificio:
    """Un edificio tal como lo publica Catastro, sin interpretar."""

    referencia: str
    uso: str | None
    # None cuando Catastro no la publica. No se sustituye por cero: son cosas distintas,
    # una es «no lo dice» y la otra «no tiene».
    superficie_construida_m2: float | None
    # Anillo exterior en coordenadas del sistema declarado, ya en pares (x, y).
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


def _contorno(edificio) -> tuple:
    """El anillo exterior de la huella, y el sistema en el que viene expresado.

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

    lista = next((p for p in edificio.iter(f"{{{NS['gml']}}}posList")), None)
    if lista is None or not lista.text:
        return [], srs

    numeros = [float(n) for n in lista.text.split()]
    return list(zip(numeros[0::2], numeros[1::2])), srs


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


def area_de_cubierta_m2(edificio: Edificio) -> float:
    """La superficie que ve el sol: el área del polígono, NO la construida.

    Se calcula por la fórmula del área de Gauss sobre el anillo exterior. Como Catastro
    publica en proyección métrica, el resultado sale en metros cuadrados sin conversión.
    """
    if len(edificio.contorno) < 3:
        return 0.0

    puntos = edificio.contorno
    # El anillo suele venir cerrado (primer punto repetido al final); si no lo está, se
    # cierra aquí, porque la fórmula lo necesita.
    if puntos[0] != puntos[-1]:
        puntos = puntos + [puntos[0]]

    doble = sum(
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(puntos, puntos[1:])
    )
    return abs(doble) / 2.0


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
