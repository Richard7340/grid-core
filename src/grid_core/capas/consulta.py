"""Preguntar a una capa oficial si un punto está afectado.

La regla de este módulo es que **un cero nunca vale por sí solo**. Hay tres formas muy
distintas de no encontrar nada y solo una permite escribir "sin afección":

    el servicio respondió y el punto está limpio     -> sin_afeccion   (concluyente)
    el servicio respondió pero la consulta iba mal   -> no_concluyente
    el servicio no contestó                          -> no_concluyente

Esta distinción no es celo excesivo. Consultando Doñana contra Red Natura con los ejes
al revés, el servidor devuelve `{"features": []}` con un HTTP 200 impecable: exactamente
lo mismo que devolvería un punto limpio de verdad. Un informe que no separe ambos casos
acabará diciendo que no hay afección ambiental en medio de un parque nacional.
"""

import json
import re
from dataclasses import dataclass

import httpx

AGENTE = {"User-Agent": "grid-core/0.1 (consulta de afecciones para prefactibilidad)"}
ESPERA = 45.0


@dataclass
class Respuesta:
    estado: str = "no_concluyente"  # afectado | sin_afeccion | no_concluyente
    cuantos: int = 0
    detalle: str = ""
    encontrado: list[dict] = None

    @property
    def es_concluyente(self) -> bool:
        return self.estado in ("afectado", "sin_afeccion")

    @property
    def apto_para_informe(self) -> bool:
        """Solo lo concluyente puede afirmarse. Lo demás se declara como no comprobado."""
        return self.es_concluyente


def punto_cql(lon: float, lat: float) -> str:
    """El punto con su SRID declarado.

    Sin el SRID, WFS 2.0.0 interpreta EPSG:4326 con el orden (latitud, longitud) y
    devuelve cero resultados sin dar ningún error. Declarándolo, el orden natural
    (longitud, latitud) funciona en todas las versiones.
    """
    return f"SRID=4326;POINT({lon} {lat})"


def interpretar(codigo: int, cuerpo: str) -> Respuesta:
    """Traduce la respuesta cruda del servicio, distinguiendo el vacío del fallo."""
    if codigo != 200:
        return Respuesta(detalle=f"HTTP {codigo}")

    if "ServiceException" in cuerpo or "ExceptionReport" in cuerpo:
        mensaje = re.sub(r"<[^>]+>", " ", cuerpo)[:120].strip()
        return Respuesta(detalle=f"excepción del servicio: {re.sub(r'\\s+', ' ', mensaje)}")

    try:
        documento = json.loads(cuerpo)
    except (ValueError, TypeError):
        return Respuesta(detalle="la respuesta no es JSON: no se puede dar por vacía")

    if not isinstance(documento, dict) or "features" not in documento:
        return Respuesta(detalle="respuesta sin lista de elementos")

    elementos = documento["features"]
    if elementos:
        return Respuesta(
            estado="afectado",
            cuantos=len(elementos),
            encontrado=[e.get("properties", {}) for e in elementos],
        )
    return Respuesta(estado="sin_afeccion")


def consultar_wfs(
    url: str, capa: str, lon: float, lat: float, tiempo_maximo: float = ESPERA
) -> Respuesta:
    """¿Toca este punto alguna geometría de la capa? Devuelve también qué tocó."""
    parametros = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": capa,
        "outputFormat": "application/json",
        "count": "10",
        "CQL_FILTER": f"INTERSECTS(geom,{punto_cql(lon, lat)})",
    }

    try:
        with httpx.Client(
            timeout=tiempo_maximo, follow_redirects=True, headers=AGENTE, verify=False
        ) as cliente:
            respuesta = cliente.get(url, params=parametros)
    except Exception as error:
        return Respuesta(detalle=f"{type(error).__name__}: {str(error)[:90]}")

    return interpretar(respuesta.status_code, respuesta.text)
