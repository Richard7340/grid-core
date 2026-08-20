"""API HTTP interna: la capa 2 servida por 127.0.0.1, para consumidores internos.

NO es una API pública. Se ata a 127.0.0.1 (ver la unidad de servicio en despliegue/) y
existe para que el mapa, scripts u otros procesos de la casa pidan los datos por HTTP sin
tocar la base directamente. La decisión de no exponerla a internet es de soberanía y de
superficie de ataque: quien quiera abrir esto al mundo tendrá que poner auth delante, y
eso es una decisión aparte, no un descuido.

Cada endpoint solo traduce la petición HTTP a una llamada de `grid_core.api.consultas` y
devuelve su JSON tal cual. Ni una query SQL vive aquí: si aparece una, va en la capa 2.
La validación de rango de las coordenadas la hace FastAPI en la firma, así que una
latitud imposible sale como 422 (error del cliente) y no como un 500 con traceback.
"""

from fastapi import FastAPI, Query

from grid_core.api import consultas

app = FastAPI(
    title="grid-core · API interna",
    description="Datos de la red eléctrica española y del desarrollo de renovables. "
    "Uso interno (127.0.0.1); no expuesta a internet.",
    version="1.0.0",
)

LAT = Query(ge=-90, le=90, description="Latitud en grados (WGS84)")
LON = Query(ge=-180, le=180, description="Longitud en grados (WGS84)")


@app.get("/salud")
def salud() -> dict:
    """Latido del servicio, sin tocar la base."""
    return {"estado": "vivo", "servicio": "grid-core API interna"}


@app.get("/red_cerca_de")
def red_cerca_de(lat: float = LAT, lon: float = LON, radio_km: float = 5.0) -> dict:
    """Nudos y subestaciones con capacidad libre alrededor de un punto."""
    return consultas.red_cerca_de(lat=lat, lon=lon, radio_km=radio_km)


@app.get("/evaluar_punto")
def evaluar_punto(
    lat: float = LAT, lon: float = LON,
    tecnologia: str = "FV", potencia_mw: float | None = None,
) -> dict:
    """Expediente de un punto: capacidad, restricciones, dictamen y superficie."""
    return consultas.evaluar_punto(
        lat=lat, lon=lon, tecnologia=tecnologia, potencia_mw=potencia_mw,
    )


@app.get("/tramitacion_de")
def tramitacion_de(
    comunidad: str, tecnologia: str,
    potencia_mw: float | None = None, tension_kv: float | None = None,
) -> dict:
    """Camino hasta Ready-to-Build con hitos y plazos. La tensión decide si es
    transporte o distribución, que son caminos distintos."""
    return consultas.tramitacion_de(
        comunidad=comunidad, tecnologia=tecnologia,
        potencia_mw=potencia_mw, tension_kv=tension_kv,
    )


@app.get("/ficha_de_parcela")
def ficha_de_parcela(referencia_catastral: str) -> dict:
    """Edificio/cubierta de una parcela, con su restricción calculada."""
    return consultas.ficha_de_parcela(referencia_catastral=referencia_catastral)
