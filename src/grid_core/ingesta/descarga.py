"""Descarga de ficheros públicos de capacidad.

Dos reglas aprendidas mirando los portales de verdad:
- NUNCA usar HEAD: el WAF de REE devuelve 403 a las peticiones HEAD y 200 a las GET.
- No martillear: estos son servicios públicos y se visitan una vez al mes.
"""

import hashlib
import time

import httpx

AGENTE = "grid-core/0.1 (consulta mensual de capacidad de acceso publicada)"
ESPERA = 30.0
INTENTOS = 3
ESPERA_ENTRE = 2.0


class DescargaFallida(RuntimeError):
    """No se pudo obtener el fichero."""


def huella(contenido: bytes) -> str:
    """sha256 en hexadecimal, para dejar constancia de qué se cargó exactamente."""
    return hashlib.sha256(contenido).hexdigest()


def descargar(
    url: str,
    tiempo_maximo: float = ESPERA,
    intentos: int = INTENTOS,
    espera_entre: float = ESPERA_ENTRE,
) -> bytes:
    """Descarga con reintentos: un cron mensual no puede fallar el mes entero por un
    corte de un segundo del portal.

    Reintenta ante un fallo de conexión (httpx.HTTPError) o una respuesta 5xx, con
    espera creciente (espera_entre, el doble, el cuádruple...) para no martillear un
    servicio público. Un 4xx (404, 403...) no mejora insistiendo, así que no se reintenta.
    """
    ultimo_error: Exception | None = None

    for intento in range(1, intentos + 1):
        try:
            with httpx.Client(
                timeout=tiempo_maximo, follow_redirects=True, headers={"User-Agent": AGENTE}
            ) as cliente:
                respuesta = cliente.get(url)
        except httpx.HTTPError as error:
            ultimo_error = DescargaFallida(f"No se pudo conectar con {url}: {error}")
        else:
            if respuesta.status_code == 200:
                return respuesta.content
            if respuesta.status_code < 500:
                # 4xx: insistir no lo arregla.
                raise DescargaFallida(f"{url} respondió {respuesta.status_code}")
            ultimo_error = DescargaFallida(f"{url} respondió {respuesta.status_code}")

        if intento < intentos:
            time.sleep(espera_entre * (2 ** (intento - 1)))

    raise DescargaFallida(
        f"{url} siguió fallando tras {intentos} intentos: {ultimo_error}"
    ) from ultimo_error
