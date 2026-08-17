"""Parcelas catastrales: lo que se sabe de un trozo concreto de suelo.

El catastro publica referencia, superficie y geometría de toda España, gratis y sin pedir
permiso a nadie. Lo que no publica es si está en venta ni a qué precio, porque eso solo lo
sabe quien la vende.

Por eso el precio vive aparte, como dato opcional con su origen. Una parcela sin precio se
puede evaluar igual —si cabe el proyecto, si está afectada, a qué distancia queda del
nudo— y eso ya es la mayor parte del trabajo. El precio se enchufa cuando exista.
"""

import re
from dataclasses import dataclass

M2_POR_HECTAREA = 10_000


@dataclass
class PrecioParcela:
    importe_eur: float
    origen: str
    fecha: str

    def eur_por_ha(self, superficie_ha: float) -> float:
        return self.importe_eur / superficie_ha if superficie_ha else 0.0


@dataclass
class Parcela:
    referencia: str
    superficie_m2: float
    geometria_wkt: str
    precio: PrecioParcela | None = None

    @property
    def superficie_ha(self) -> float:
        return self.superficie_m2 / M2_POR_HECTAREA


def leer_parcelas_gml(gml: str) -> list[Parcela]:
    """Las parcelas de una respuesta del WFS del Catastro.

    Se guarda la lista de coordenadas tal cual viene; convertirla a geometría es trabajo
    de PostGIS, que es quien va a medir intersecciones y distancias.
    """
    parcelas = []
    for bloque in re.split(r"(?=<cp:CadastralParcel\b)", gml)[1:]:
        area = re.search(r"<cp:areaValue[^>]*>([\d.]+)</cp:areaValue>", bloque)
        referencia = re.search(
            r"<cp:nationalCadastralReference>([^<]+)</cp:nationalCadastralReference>", bloque
        )
        pos = re.search(r"<gml:posList[^>]*>([^<]+)</gml:posList>", bloque)
        if not (area and referencia):
            continue
        parcelas.append(Parcela(
            referencia=referencia.group(1).strip(),
            superficie_m2=float(area.group(1)),
            geometria_wkt=(pos.group(1).strip() if pos else ""),
        ))
    return parcelas


def cabe_en(parcela: Parcela, necesarias_ha: float) -> bool:
    return parcela.superficie_ha >= necesarias_ha


def superficie_conjunta(parcelas: list[Parcela]) -> float:
    """Hectáreas sumando varias parcelas. Casi ningún proyecto cabe en una sola."""
    return sum(p.superficie_ha for p in parcelas)
