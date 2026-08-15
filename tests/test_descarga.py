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


def test_se_pueden_enviar_cabeceras_de_navegador(monkeypatch):
    """i-DE va detrás de Akamai Bot Manager, que responde 503 a cualquier cliente que no
    parezca un navegador. Su robots.txt permite estas rutas y el dato es de publicación
    obligatoria, así que se accede presentándose como navegador, una vez al mes."""
    from grid_core.ingesta.descarga import CABECERAS_NAVEGADOR

    visto = {}

    class RespuestaFalsa:
        status_code = 200
        content = b"Gestor de red;Provincia\n"

    class ClienteFalso:
        def __init__(self, *a, **k):
            visto.update(k.get("headers") or {})

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kwargs):
            return RespuestaFalsa()

    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", ClienteFalso)

    descargar("https://www.i-de.es/documents/d/guest/x", cabeceras=CABECERAS_NAVEGADOR)

    assert visto["User-Agent"].startswith("Mozilla/")
    assert "es-ES" in visto["Accept-Language"]


def test_sin_cabeceras_sigue_identificandose_como_grid_core(monkeypatch):
    """Lo normal es decir quiénes somos. El disfraz es la excepción, no la regla."""
    visto = {}

    class RespuestaFalsa:
        status_code = 200
        content = b"x"

    class ClienteFalso:
        def __init__(self, *a, **k):
            visto.update(k.get("headers") or {})

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kwargs):
            return RespuestaFalsa()

    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", ClienteFalso)

    descargar("https://ejemplo.test/f.csv")

    assert visto["User-Agent"].startswith("grid-core/")
