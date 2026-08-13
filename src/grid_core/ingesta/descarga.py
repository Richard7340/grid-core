"""Descarga de ficheros públicos de capacidad.

Dos reglas aprendidas mirando los portales de verdad:
- NUNCA usar HEAD: el WAF de REE devuelve 403 a las peticiones HEAD y 200 a las GET.
- No martillear: estos son servicios públicos y se visitan una vez al mes.
"""

import hashlib

import httpx

AGENTE = "grid-core/0.1 (consulta mensual de capacidad de acceso publicada)"
ESPERA = 30.0


class DescargaFallida(RuntimeError):
    """No se pudo obtener el fichero."""


def huella(contenido: bytes) -> str:
    """sha256 en hexadecimal, para dejar constancia de qué se cargó exactamente."""
    return hashlib.sha256(contenido).hexdigest()


def descargar(url: str, tiempo_maximo: float = ESPERA) -> bytes:
    try:
        with httpx.Client(
            timeout=tiempo_maximo, follow_redirects=True, headers={"User-Agent": AGENTE}
        ) as cliente:
            respuesta = cliente.get(url)
    except httpx.HTTPError as error:
        raise DescargaFallida(f"No se pudo conectar con {url}: {error}") from error

    if respuesta.status_code != 200:
        raise DescargaFallida(f"{url} respondió {respuesta.status_code}")

    return respuesta.content
