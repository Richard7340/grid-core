"""Deducción del huso UTM, que los CSV mensuales no incluyen.

Se parte de la provincia y SIEMPRE se comprueba que el punto resultante cae dentro de
España. Si no cae, se prueban los demás husos. Es preferible descartar un punto a
colocarlo en medio del Atlántico.
"""

from grid_core.calidad.ccaa import _normalizar
from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84

HUSO_POR_PROVINCIA = {
    "a coruna": 29, "lugo": 29, "pontevedra": 29, "ourense": 29, "orense": 29,
    "asturias": 29, "zamora": 29, "salamanca": 29, "caceres": 29, "badajoz": 29,
    "huelva": 29, "leon": 29,
    "girona": 31, "gerona": 31, "barcelona": 31, "lleida": 31, "lerida": 31,
    "tarragona": 31, "illes balears": 31, "islas baleares": 31, "baleares": 31,
    "las palmas": 28, "santa cruz de tenerife": 28,
}

HUSOS_A_PROBAR = (30, 29, 31, 28)

# Recuadros donde puede caer un punto español: península y Baleares, más Canarias.
RECUADROS = (
    (-9.6, 35.8, 4.6, 44.0),
    (-18.3, 27.5, -13.3, 29.5),
)


def es_de_espana(lon: float, lat: float) -> bool:
    return any(x0 <= lon <= x1 and y0 <= lat <= y1 for x0, y0, x1, y1 in RECUADROS)


def deducir_huso(
    x: float, y: float, provincia: str | None
) -> tuple[int | None, float | None, float | None]:
    """Devuelve (huso, lon, lat). Si ningún huso deja el punto en España, devuelve (None, None, None)."""
    if x is None or y is None:
        return (None, None, None)

    candidatos = []
    preferido = HUSO_POR_PROVINCIA.get(_normalizar(provincia or ""))
    if preferido:
        candidatos.append(preferido)
    candidatos.extend(h for h in HUSOS_A_PROBAR if h not in candidatos)

    for huso in candidatos:
        try:
            lon, lat = utm_a_wgs84(x, y, huso)
        except (HusoDesconocido, ValueError):
            continue
        if es_de_espana(lon, lat):
            return (huso, lon, lat)

    return (None, None, None)
