import pytest

from grid_core.ingesta.descarga import DescargaFallida, descargar, huella


def test_la_huella_es_estable():
    assert huella(b"hola") == huella(b"hola")
    assert huella(b"hola") != huella(b"adios")
    assert len(huella(b"hola")) == 64


def test_descarga_devuelve_los_bytes(monkeypatch):
    class RespuestaFalsa:
        status_code = 200
        content = b"col1;col2\n1;2\n"

    class ClienteFalso:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kwargs):
            return RespuestaFalsa()

    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", ClienteFalso)

    contenido = descargar("https://ejemplo.test/fichero.csv")

    assert contenido.startswith(b"col1;col2")


def test_un_error_http_se_convierte_en_descarga_fallida(monkeypatch):
    """Un 5xx persistente agota los reintentos (ver test_descarga_reintentos.py para el
    detalle de cuántas veces y con qué espera): aquí solo importa que acaba fallando."""
    class RespuestaFalsa:
        status_code = 503
        content = b""

    class ClienteFalso:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kwargs):
            return RespuestaFalsa()

    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", ClienteFalso)
    monkeypatch.setattr("grid_core.ingesta.descarga.time.sleep", lambda s: None)

    with pytest.raises(DescargaFallida) as error:
        descargar("https://ejemplo.test/fichero.csv")

    assert "503" in str(error.value)
