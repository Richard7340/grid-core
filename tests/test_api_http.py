"""La API HTTP interna: la fachada que sirve la capa 2 por 127.0.0.1.

No es una API pública. Existe para que consumidores internos (el mapa, scripts, el propio
MCP si algún día habla HTTP) pidan los datos por red sin acceso crudo a la base. Solo
traduce HTTP a llamada de la capa 2 y devuelve su JSON; ni una query vive aquí.

Los tests mockean la capa 2 a propósito: comprueban que el endpoint traduce bien
(parámetros, tipos, forma de la respuesta), no que la consulta sea correcta, que eso ya lo
verifican los tests de `consultas`. Así no tocan la base y no compiten con el resto de la
suite por ella.
"""

from unittest.mock import patch

from fastapi.testclient import TestClient

from grid_core.api.http import app

cliente = TestClient(app)


def test_salud_responde_sin_tocar_la_base():
    r = cliente.get("/salud")
    assert r.status_code == 200
    assert r.json()["estado"] == "vivo"


def test_red_cerca_de_traduce_los_parametros_y_devuelve_el_json():
    with patch("grid_core.api.http.consultas") as m:
        m.red_cerca_de.return_value = {"comunidad": "Aragón", "nudos": []}
        r = cliente.get("/red_cerca_de", params={"lat": 41.65, "lon": -0.88, "radio_km": 25})
    assert r.status_code == 200
    assert r.json()["comunidad"] == "Aragón"
    m.red_cerca_de.assert_called_once_with(lat=41.65, lon=-0.88, radio_km=25.0)


def test_red_cerca_de_usa_el_radio_por_defecto_si_no_se_da():
    with patch("grid_core.api.http.consultas") as m:
        m.red_cerca_de.return_value = {}
        cliente.get("/red_cerca_de", params={"lat": 41.0, "lon": -1.0})
    assert m.red_cerca_de.call_args.kwargs["radio_km"] == 5.0


def test_evaluar_punto_pasa_tecnologia_y_potencia_opcional():
    with patch("grid_core.api.http.consultas") as m:
        m.evaluar_punto.return_value = {"cobertura": {}}
        cliente.get("/evaluar_punto", params={
            "lat": 38.35, "lon": -0.53, "tecnologia": "FV", "potencia_mw": 50,
        })
    m.evaluar_punto.assert_called_once_with(
        lat=38.35, lon=-0.53, tecnologia="FV", potencia_mw=50.0,
    )


def test_tramitacion_de_expone_la_tension_que_decide_el_camino():
    with patch("grid_core.api.http.consultas") as m:
        m.tramitacion_de.return_value = {"hitos": []}
        cliente.get("/tramitacion_de", params={
            "comunidad": "Aragón", "tecnologia": "FV", "potencia_mw": 50, "tension_kv": 220,
        })
    m.tramitacion_de.assert_called_once_with(
        comunidad="Aragón", tecnologia="FV", potencia_mw=50.0, tension_kv=220.0,
    )


def test_ficha_de_parcela_toma_la_referencia():
    with patch("grid_core.api.http.consultas") as m:
        m.ficha_de_parcela.return_value = {"cobertura": {}}
        cliente.get("/ficha_de_parcela", params={"referencia_catastral": "ABC123"})
    m.ficha_de_parcela.assert_called_once_with(referencia_catastral="ABC123")


def test_una_latitud_imposible_es_error_de_cliente_no_de_servidor():
    """Coordenada fuera de rango: 422, no un 500 con un traceback."""
    r = cliente.get("/red_cerca_de", params={"lat": 999, "lon": -0.88})
    assert r.status_code == 422
