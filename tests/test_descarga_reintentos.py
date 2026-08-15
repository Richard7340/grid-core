"""Reintentos en la descarga: la CNMC corta peticiones a veces, y un cron mensual no
puede fallar el mes entero por un corte de un segundo.

Sin red: se parchea tanto httpx.Client como time.sleep, para no ralentizar la suite ni
depender de que el servicio real esté arriba.
"""

import httpx
import pytest

from grid_core.ingesta.descarga import DescargaFallida, descargar


class _RespuestaFalsa:
    def __init__(self, status_code: int, content: bytes = b""):
        self.status_code = status_code
        self.content = content


class _ClienteFalso:
    """Simula httpx.Client devolviendo una respuesta (o lanzando) distinta cada llamada."""

    def __init__(self, respuestas):
        self._respuestas = list(respuestas)
        self.llamadas = 0

    def __call__(self, *a, **k):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, url, **kwargs):
        self.llamadas += 1
        siguiente = self._respuestas.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return siguiente


@pytest.fixture(autouse=True)
def sin_espera_real(monkeypatch):
    """La suite no puede tardar 2+4+8 segundos por cada test de reintentos."""
    esperas = []
    monkeypatch.setattr(
        "grid_core.ingesta.descarga.time.sleep", lambda s: esperas.append(s)
    )
    return esperas


def test_reintenta_un_fallo_de_conexion_y_acaba_bien_al_segundo_intento(
    monkeypatch, sin_espera_real
):
    cliente = _ClienteFalso([
        httpx.ConnectError("corte de red"),
        _RespuestaFalsa(200, b"col1;col2\n1;2\n"),
    ])
    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", cliente)

    contenido = descargar("https://ejemplo.test/fichero.csv")

    assert contenido.startswith(b"col1;col2")
    assert cliente.llamadas == 2


def test_no_reintenta_un_404(monkeypatch, sin_espera_real):
    cliente = _ClienteFalso([_RespuestaFalsa(404)])
    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", cliente)

    with pytest.raises(DescargaFallida):
        descargar("https://ejemplo.test/fichero.csv")

    assert cliente.llamadas == 1
    assert sin_espera_real == []


def test_no_reintenta_un_403(monkeypatch, sin_espera_real):
    cliente = _ClienteFalso([_RespuestaFalsa(403)])
    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", cliente)

    with pytest.raises(DescargaFallida):
        descargar("https://ejemplo.test/fichero.csv")

    assert cliente.llamadas == 1


def test_reintenta_un_503(monkeypatch, sin_espera_real):
    cliente = _ClienteFalso([
        _RespuestaFalsa(503),
        _RespuestaFalsa(200, b"ok"),
    ])
    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", cliente)

    contenido = descargar("https://ejemplo.test/fichero.csv")

    assert contenido == b"ok"
    assert cliente.llamadas == 2


def test_respeta_el_numero_de_intentos_y_luego_lanza_descarga_fallida(
    monkeypatch, sin_espera_real
):
    cliente = _ClienteFalso([
        _RespuestaFalsa(503),
        _RespuestaFalsa(503),
        _RespuestaFalsa(503),
    ])
    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", cliente)

    with pytest.raises(DescargaFallida) as error:
        descargar("https://ejemplo.test/fichero.csv", intentos=3)

    assert cliente.llamadas == 3
    assert "3" in str(error.value)


def test_la_espera_entre_intentos_crece(monkeypatch, sin_espera_real):
    cliente = _ClienteFalso([
        _RespuestaFalsa(503),
        _RespuestaFalsa(503),
        _RespuestaFalsa(200, b"ok"),
    ])
    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", cliente)

    descargar("https://ejemplo.test/fichero.csv", intentos=3, espera_entre=2.0)

    assert sin_espera_real == [2.0, 4.0]
