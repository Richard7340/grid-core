"""Conversión de coordenadas UTM a geográficas.

España peninsular y Baleares: ETRS89, husos 29/30/31 (EPSG 25829/25830/25831).
Canarias: REGCAN95, huso 28 (EPSG 25828).
"""

from functools import lru_cache

from pyproj import Transformer

EPSG_POR_HUSO = {28: 25828, 29: 25829, 30: 25830, 31: 25831}


class HusoDesconocido(ValueError):
    """El huso no corresponde a ninguno usado en España."""


@lru_cache(maxsize=8)
def _transformador(huso: int) -> Transformer:
    epsg = EPSG_POR_HUSO.get(huso)
    if epsg is None:
        raise HusoDesconocido(
            f"Huso {huso} fuera de España. Válidos: {sorted(EPSG_POR_HUSO)}"
        )
    return Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True)


def utm_a_wgs84(x: float, y: float, huso: int) -> tuple[float, float]:
    """Devuelve (lon, lat) a partir de UTM. Lanza HusoDesconocido si el huso no es de España."""
    if x is None or y is None:
        raise TypeError("Las coordenadas UTM no pueden ser nulas")
    lon, lat = _transformador(int(huso)).transform(float(x), float(y))
    return lon, lat
