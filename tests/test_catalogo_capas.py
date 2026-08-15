"""El catálogo de capas: un JSON con lo que cada servicio respondió y cuándo.

No es una lista de enlaces. De cada servicio guarda qué publica de verdad, en qué versión
del protocolo, si estaba vivo la última vez que se preguntó y de qué página oficial salió.
Así se puede usar como configuración del sistema y como fuente para QGIS sin que nadie
tenga que fiarse de una URL escrita hace año y medio.
"""

import json

from grid_core.capas.catalogo import (
    Entrada,
    capas_de_tema,
    cargar,
    guardar,
    por_severidad,
    verificar,
    vivos,
)
from grid_core.capas.sonda import Servicio


def _entrada(**cambios) -> Entrada:
    base = dict(
        id="iepnb_rn2000",
        organismo="MITECO / IEPNB",
        ambito="nacional",
        tema="espacios_protegidos",
        severidad="bloqueante",
        url="https://geoserver.iepnb.es/geoserver/RN2000/rn2000/wfs",
        protocolo="WFS",
        fuente_documental="https://www.miteco.gob.es/...",
    )
    base.update(cambios)
    return Entrada(**base)


def test_una_entrada_recien_declarada_no_esta_verificada():
    assert _entrada().estado == "sin_sondear"
    assert _entrada().verificado_en is None


def test_verificar_rellena_lo_que_dijo_el_servidor():
    def sonda_falsa(url, protocolo, **kwargs):
        return Servicio(
            url=url, protocolo=protocolo, version="2.0.0", titulo="Red Natura 2000",
            capas=[("RN2000:rn2000", "Red Natura 2000")], estado="vivo",
        )

    catalogo = [_entrada()]
    verificar(catalogo, sondear=sonda_falsa, ahora="2026-08-15T18:00:00Z")

    assert catalogo[0].estado == "vivo"
    assert catalogo[0].version == "2.0.0"
    assert catalogo[0].capas == [
        {
            "nombre": "RN2000:rn2000",
            "titulo": "Red Natura 2000",
            "temas": ["espacios_naturales_protegidos", "red_natura_2000"],
        }
    ]
    assert catalogo[0].verificado_en == "2026-08-15T18:00:00Z"


def test_un_servicio_caido_queda_registrado_con_su_motivo():
    """No se borra: se deja con el motivo, para saber que se intentó y qué pasó."""
    def sonda_falsa(url, protocolo, **kwargs):
        return Servicio(
            url=url, protocolo=protocolo, estado="error",
            detalle="excepción del servicio: Referencia a objeto no establecida",
        )

    catalogo = [_entrada()]
    verificar(catalogo, sondear=sonda_falsa, ahora="2026-08-15T18:00:00Z")

    assert catalogo[0].estado == "error"
    assert "Referencia a objeto" in catalogo[0].detalle
    assert catalogo[0].verificado_en == "2026-08-15T18:00:00Z"


def test_vivos_deja_fuera_lo_que_no_responde():
    catalogo = [
        _entrada(id="bueno", estado="vivo"),
        _entrada(id="roto", estado="error"),
        _entrada(id="vacio", estado="sin_capas"),
    ]

    assert [e.id for e in vivos(catalogo)] == ["bueno"]


def test_se_pueden_pedir_solo_las_bloqueantes():
    """Las que matan un proyecto se consultan siempre; las demás, según el caso."""
    catalogo = [
        _entrada(id="natura", severidad="bloqueante"),
        _entrada(id="pendiente", severidad="condicionante_medio"),
    ]

    assert [e.id for e in por_severidad(catalogo, "bloqueante")] == ["natura"]


def test_va_y_vuelve_del_json_sin_perder_nada(tmp_path):
    ruta = tmp_path / "catalogo.json"
    catalogo = [_entrada(estado="vivo", version="2.0.0", verificado_en="2026-08-15T18:00:00Z")]

    guardar(catalogo, ruta)
    recuperado = cargar(ruta)

    assert recuperado == catalogo


def test_el_json_es_legible_por_una_persona(tmp_path):
    """Se versiona en git y se lee a mano: con sangría y sin escapar las tildes."""
    ruta = tmp_path / "catalogo.json"
    guardar([_entrada(organismo="Xunta de Galicia — Medio Ambiente")], ruta)

    texto = ruta.read_text(encoding="utf-8")

    assert "Xunta de Galicia — Medio Ambiente" in texto
    assert "\n  " in texto
    assert json.loads(texto)["servicios"][0]["tema"] == "espacios_protegidos"


def test_una_capa_sin_fuente_publica_se_declara_y_no_se_sondea():
    """Gasoductos y servidumbres aeronáuticas no tienen servicio público nacional.

    Callarlas sería peor que no tenerlas: el análisis daría 'sin afección' sobre una capa
    que nunca se consultó. Se declaran sin URL, y el informe puede decir que ahí hace
    falta verificación manual.
    """
    llamadas = []

    def sonda_falsa(url, protocolo, **kwargs):
        llamadas.append(url)
        raise AssertionError("no se debe sondear una entrada sin URL")

    catalogo = [
        Entrada(
            id="gasoductos", organismo="—", ambito="nacional", tema="gasoductos",
            severidad="condicionante_alto", url="", protocolo="",
            estado="sin_fuente_publica",
            detalle="Enagás solo ofrece SITGAS, portal B2B. Verificación manual.",
        )
    ]
    verificar(catalogo, sondear=sonda_falsa, ahora="2026-08-15T18:00:00Z")

    assert llamadas == []
    assert catalogo[0].estado == "sin_fuente_publica"
    assert catalogo[0].verificado_en == "2026-08-15T18:00:00Z"


def test_al_verificar_cada_capa_queda_etiquetada_con_su_tema():
    """El catálogo no guarda solo cómo se llama la capa, sino a qué pregunta responde.
    Sin esto habría que adivinar cuál de las 1.307 capas de Navarra es la inundabilidad."""
    def sonda_falsa(url, protocolo, **kwargs):
        return Servicio(
            url=url, protocolo=protocolo, version="1.3.0", estado="vivo",
            capas=[
                ("13", "Zonas Inundables SNCZI T=100 años"),
                ("1", "Mapa del potencial de Radón del CSN"),
            ],
        )

    catalogo = [_entrada()]
    verificar(catalogo, sondear=sonda_falsa, ahora="2026-08-15T18:00:00Z")

    assert catalogo[0].capas[0]["temas"] == ["zonas_inundables"]
    assert catalogo[0].capas[1]["temas"] == []


def test_se_pueden_pedir_las_capas_que_responden_a_un_tema():
    catalogo = [
        _entrada(
            id="cantabria_riesgos", ambito="Cantabria", estado="vivo",
            capas=[
                {"nombre": "13", "titulo": "Zonas Inundables SNCZI", "temas": ["zonas_inundables"]},
                {"nombre": "1", "titulo": "Radón", "temas": []},
            ],
        ),
        _entrada(id="otro", estado="error", capas=[]),
    ]

    encontradas = capas_de_tema(catalogo, "zonas_inundables")

    assert encontradas == [("cantabria_riesgos", "13", "Zonas Inundables SNCZI")]


def test_las_capas_de_un_servicio_caido_no_se_ofrecen():
    """Si el servicio no responde, su capa no sirve aunque esté catalogada."""
    catalogo = [
        _entrada(
            id="roto", estado="error",
            capas=[{"nombre": "13", "titulo": "Inundables", "temas": ["zonas_inundables"]}],
        )
    ]

    assert capas_de_tema(catalogo, "zonas_inundables") == []
