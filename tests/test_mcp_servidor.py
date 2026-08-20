"""La capa 3 del conector: las tools que ve la IA del usuario.

Aquí se prueba lo ÚNICO que hace esta capa: traducir. Una petición que llega por el
protocolo MCP se convierte en una llamada a la capa 2, y lo que la capa 2 devuelve sale
tal cual, sin recortar. Si en algún test hiciera falta una base de datos, o un nudo, o
una referencia catastral de verdad, sería la señal de que se ha colado lógica de datos
donde no toca.

Por eso todo corre contra un DOBLE de la capa 2. No es solo comodidad para trabajar en
paralelo mientras la capa 2 se escribe: es que un test que necesite PostGIS para saber si
un argumento llegó bien estaría midiendo otra cosa.
"""

import asyncio
import json
import re

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from grid_core.mcp.server import crear_servidor

# Una respuesta cualquiera de la capa 2, con el bloque de cobertura que lleva la
# honestidad del núcleo. Da igual lo que diga: lo que se prueba es que llega entera.
RESPUESTA = {
    "consulta": {"lat": 40.4, "lon": -3.7, "radio_km": 5.0},
    "nudos": [{"nombre": "ALGO 220", "margen_mw": 12.5}],
    "cobertura": {"capas_territoriales_consultadas": False, "capas_que_tocan": 0},
}


class DobleDeLaApi:
    """Se hace pasar por `grid_core.api.consultas` y apunta con qué la llamaron."""

    def __init__(self, respuesta=None, error=None):
        self.respuesta = RESPUESTA if respuesta is None else respuesta
        self.error = error
        self.llamadas = []

    def _registrar(self, nombre, **kwargs):
        self.llamadas.append((nombre, kwargs))
        if self.error is not None:
            raise self.error
        return self.respuesta

    def red_cerca_de(self, **kwargs):
        return self._registrar("red_cerca_de", **kwargs)

    def evaluar_punto(self, **kwargs):
        return self._registrar("evaluar_punto", **kwargs)

    def tramitacion_de(self, **kwargs):
        return self._registrar("tramitacion_de", **kwargs)

    def ficha_de_parcela(self, **kwargs):
        return self._registrar("ficha_de_parcela", **kwargs)


def llamar(servidor, tool, argumentos):
    """Invoca una tool como lo haría un cliente MCP y devuelve el JSON ya parseado."""
    resultado = asyncio.run(servidor.call_tool(tool, argumentos))
    return json.loads(resultado.content[0].text)


def tools(servidor):
    return asyncio.run(servidor.list_tools())


def test_expone_las_cuatro_consultas_de_la_capa_2():
    servidor = crear_servidor(api=DobleDeLaApi())

    assert {t.name for t in tools(servidor)} == {
        "red_cerca_de",
        "evaluar_punto",
        "tramitacion_de",
        "ficha_de_parcela",
    }


def test_cada_tool_explica_cuando_usarla_y_no_como_esta_hecha():
    """La descripción la lee un modelo para decidir, no un programador para llamar.

    Nombrar aquí la tabla, la función del núcleo o el motor de base de datos no le dice a
    una IA en qué situación sirve esta tool, que es lo único que necesita saber.
    """
    servidor = crear_servidor(api=DobleDeLaApi())

    for t in tools(servidor):
        assert t.description, f"{t.name} sin descripción"
        assert len(t.description) > 60, f"{t.name}: descripción demasiado escueta"
        # Palabras completas: «dict» a secas cazaba «dictamen», que es lenguaje de
        # negocio y de los buenos.
        interna = r"\b(postgis|sql|psycopg|dict|json|capa 2|contexto_de)\b"
        assert not re.search(interna, t.description.lower()), t.name


def test_red_cerca_de_pasa_el_punto_y_el_radio_a_la_api():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(servidor, "red_cerca_de", {"lat": 40.4, "lon": -3.7, "radio_km": 12})

    assert doble.llamadas == [
        ("red_cerca_de", {"lat": 40.4, "lon": -3.7, "radio_km": 12.0})
    ]


def test_red_cerca_de_busca_en_cinco_kilometros_cuando_no_se_pide_radio():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(servidor, "red_cerca_de", {"lat": 40.4, "lon": -3.7})

    assert doble.llamadas[0][1]["radio_km"] == 5.0


def test_evaluar_punto_pasa_la_tecnologia_y_la_potencia():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(
        servidor,
        "evaluar_punto",
        {"lat": 41.1, "lon": -1.2, "tecnologia": "FV", "potencia_mw": 49.9},
    )

    assert doble.llamadas == [
        (
            "evaluar_punto",
            {"lat": 41.1, "lon": -1.2, "tecnologia": "FV", "potencia_mw": 49.9},
        )
    ]


def test_evaluar_punto_contesta_sin_potencia_porque_esa_es_la_primera_pregunta():
    """«¿Qué cabe aquí?» va antes que «¿cabe esto?».

    La capa 2 sabe responderla: calcula la potencia instalable por superficie sin que
    nadie le diga cuánto quiere poner. Exigir la potencia cerraría la consulta con la
    que empieza cualquiera que mira un terreno por primera vez.
    """
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(servidor, "evaluar_punto", {"lat": 41.1, "lon": -1.2, "tecnologia": "FV"})

    assert doble.llamadas[0][1]["potencia_mw"] is None


def test_tramitacion_de_pasa_la_comunidad_la_tecnologia_y_la_potencia():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(
        servidor,
        "tramitacion_de",
        {"comunidad": "Aragón", "tecnologia": "eólica", "potencia_mw": 30},
    )

    assert doble.llamadas == [
        (
            "tramitacion_de",
            {
                "comunidad": "Aragón",
                "tecnologia": "eólica",
                "potencia_mw": 30.0,
                "tension_kv": None,
            },
        )
    ]


def test_tramitacion_de_sigue_valiendo_sin_potencia():
    """El camino hasta RtB es el mismo para cualquier tamaño; las condiciones no.

    Quien pregunta por el procedimiento de una comunidad todavía no tiene por qué haber
    decidido cuántos megavatios pone. Exigírselo cerraría la consulta más frecuente.
    """
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(servidor, "tramitacion_de", {"comunidad": "Galicia", "tecnologia": "FV"})

    assert doble.llamadas[0][1]["potencia_mw"] is None


def test_tramitacion_de_pasa_la_tension_porque_decide_transporte_o_distribucion():
    """No es un dato cosmético: son dos caminos distintos.

    Con tensión de transporte la propuesta previa la resuelve REE y son 60 días hábiles;
    en distribución son 30 y los hitos no son los mismos. Preguntar por la tramitación
    sin poder decir a qué tensión conectas obliga a contestar por el camino de en medio,
    que no existe.
    """
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(
        servidor,
        "tramitacion_de",
        {"comunidad": "Aragón", "tecnologia": "FV", "tension_kv": 220},
    )

    assert doble.llamadas[0][1]["tension_kv"] == 220.0


def test_una_tension_negativa_no_llega_a_la_api():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    with pytest.raises(ToolError, match="[Tt]ensión"):
        llamar(
            servidor,
            "tramitacion_de",
            {"comunidad": "Aragón", "tecnologia": "FV", "tension_kv": -220},
        )

    assert doble.llamadas == []


def test_ficha_de_parcela_pasa_la_referencia_catastral():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    llamar(servidor, "ficha_de_parcela", {"referencia_catastral": "9872023VH5797S"})

    assert doble.llamadas == [
        ("ficha_de_parcela", {"referencia_catastral": "9872023VH5797S"})
    ]


def test_devuelve_lo_que_dijo_la_api_sin_tocarlo():
    """Incluido el bloque de cobertura.

    Es el que distingue «no hay restricciones» de «no se ha mirado». Si esta capa lo
    recortara por parecer ruido, la IA leería terreno libre donde nadie ha mirado nada.
    """
    servidor = crear_servidor(api=DobleDeLaApi())

    devuelto = llamar(servidor, "red_cerca_de", {"lat": 40.4, "lon": -3.7})

    assert devuelto == RESPUESTA


def test_una_latitud_imposible_ni_siquiera_llega_a_la_api():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    with pytest.raises(ToolError, match="[Ll]atitud"):
        llamar(servidor, "red_cerca_de", {"lat": 91.0, "lon": -3.7})

    assert doble.llamadas == []


def test_una_longitud_imposible_ni_siquiera_llega_a_la_api():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    with pytest.raises(ToolError, match="[Ll]ongitud"):
        llamar(servidor, "red_cerca_de", {"lat": 40.4, "lon": 200.0})

    assert doble.llamadas == []


def test_un_radio_de_cero_no_llega_a_la_api():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    with pytest.raises(ToolError, match="[Rr]adio"):
        llamar(servidor, "red_cerca_de", {"lat": 40.4, "lon": -3.7, "radio_km": 0})

    assert doble.llamadas == []


def test_una_potencia_negativa_no_llega_a_la_api():
    doble = DobleDeLaApi()
    servidor = crear_servidor(api=doble)

    with pytest.raises(ToolError, match="[Pp]otencia"):
        llamar(
            servidor,
            "evaluar_punto",
            {"lat": 40.4, "lon": -3.7, "tecnologia": "FV", "potencia_mw": -5},
        )

    assert doble.llamadas == []


def test_si_la_capa_2_falla_el_error_sube_y_no_se_devuelve_un_json_vacio():
    """Una respuesta vacía se lee como «no hay nada ahí», que es una respuesta.

    Cuando la base no contesta, lo honesto es que el cliente vea un error, no un hueco
    indistinguible de un resultado legítimo.
    """
    doble = DobleDeLaApi(error=RuntimeError("la base no responde"))
    servidor = crear_servidor(api=doble)

    with pytest.raises(ToolError, match="la base no responde"):
        llamar(servidor, "red_cerca_de", {"lat": 40.4, "lon": -3.7})


def test_sin_doble_las_tools_llaman_a_la_capa_2_de_verdad(monkeypatch):
    """El cable real, que ningún doble puede probar.

    Se salta mientras la capa 2 no esté en la rama, y se enciende sola en cuanto llegue.
    No toca la base: sustituye la función de la capa 2 por un espía y comprueba que es
    ESA la que se llama, que es justo la costura entre las dos capas.
    """
    consultas = pytest.importorskip(
        "grid_core.api.consultas", reason="la capa 2 todavía no está en la rama"
    )
    visto = {}
    monkeypatch.setattr(
        consultas,
        "red_cerca_de",
        lambda **kwargs: visto.update(kwargs) or {"ok": True},
    )

    devuelto = llamar(crear_servidor(), "red_cerca_de", {"lat": 40.4, "lon": -3.7})

    assert devuelto == {"ok": True}
    assert visto == {"lat": 40.4, "lon": -3.7, "radio_km": 5.0}
