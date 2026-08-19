"""Encontrar el canal vectorial que hay detrás de un servicio WMS.

Un WMS devuelve imágenes. Con una imagen no se puede calcular qué parte de un anillo de
prospección cae en zona protegida: hace falta la geometría. Y 102 de los 116 servicios
del catálogo son WMS, así que sin este paso el cruce de capas no se puede hacer entero.

La buena noticia es que casi ninguno es solo-WMS: detrás hay un GeoServer, un ArcGIS o un
MapServer que sí sabe servir vectores, solo que por otra URL que nadie tenía apuntada.
Este módulo sabe deducir esa URL. Comprobar que responde es otro paso, con red.
"""

import pytest

from grid_core.capas.vectorial import (
    Candidata,
    candidatas_vectoriales,
    interpretar_sondeo,
    sondear_canales_vectoriales,
    urls_de_prueba,
)
from grid_core.migraciones import aplicar_esquema


def _urls(origen: str) -> list[str]:
    return [c.url for c in candidatas_vectoriales(origen)]


def test_de_un_arcgis_wmsserver_deduce_su_rest():
    """ArcGIS sirve el WMS en /services/... y los vectores en /rest/services/...

    Es la familia más numerosa del catálogo: 38 de los 102 WMS.
    """
    candidatas = _urls(
        "https://geoservicios.cantabria.es/inspire/services/Montes/MapServer/WMSServer"
    )

    assert (
        "https://geoservicios.cantabria.es/inspire/rest/services/Montes/MapServer"
        in candidatas
    )


def test_de_un_geoserver_deduce_su_wfs():
    """En GeoServer el WFS cuelga del mismo sitio cambiando la última pieza."""
    candidatas = _urls("https://icearagon.aragon.es/geoserver/wms")

    assert "https://icearagon.aragon.es/geoserver/wfs" in candidatas


def test_prueba_el_propio_endpoint_porque_muchos_sirven_los_dos():
    """GeoServer y MapServer atienden WMS y WFS en la MISMA URL, según el parámetro.

    Las IDEs autonómicas (Andalucía, Extremadura, Canarias) van casi todas así, y si no
    se prueba el propio endpoint se dan por perdidas sin haberlo intentado.
    """
    origen = "https://www.juntadeandalucia.es/medioambiente/mapwms/REDIAM_Montes_Publicos_Andalucia"

    assert origen in _urls(origen)


def test_no_propone_dos_veces_la_misma_url():
    """Cada candidata cuesta una peticion a un servidor ajeno: repetir es maleducado."""
    candidatas = _urls("https://icearagon.aragon.es/geoserver/wms")

    assert len(candidatas) == len(set(candidatas))


def test_dice_que_protocolo_espera_de_cada_candidata():
    """Sondear un ArcGIS REST no se parece en nada a sondear un WFS: ni la URL de prueba
    ni la respuesta válida son iguales. Sin saber cuál es cada una, no se puede verificar.
    """
    candidatas = candidatas_vectoriales(
        "https://geoservicios.cantabria.es/inspire/services/Montes/MapServer/WMSServer"
    )

    protocolos = {c.protocolo for c in candidatas}
    assert "ArcGIS-REST" in protocolos


def test_no_inventa_un_wfs_colgando_de_un_endpoint_arcgis():
    """`.../MapServer/WMSServer/wfs` no existe en ningún ArcGIS del mundo.

    Cuando ya se sabe de qué familia es el servidor, probar el comodín genérico solo
    gasta una petición contra una máquina ajena para recibir un 404 seguro.
    """
    candidatas = _urls(
        "https://geoservicios.cantabria.es/inspire/services/Montes/MapServer/WMSServer"
    )

    assert not any(c.endswith("/WMSServer/wfs") for c in candidatas)


def test_un_wfs_de_verdad_se_reconoce_por_sus_capacidades():
    resultado = interpretar_sondeo(
        "WFS", 200,
        b'<?xml version="1.0"?><wfs:WFS_Capabilities version="2.0.0" '
        b'xmlns:wfs="http://www.opengis.net/wfs/2.0"></wfs:WFS_Capabilities>',
    )

    assert resultado.sirve_vectores is True


def test_un_error_del_servidor_no_cuenta_como_wfs_aunque_responda_200():
    """La trampa de las IDEs: contestan 200 con un ServiceException dentro.

    Fiarse del codigo HTTP daria por vivo un canal que no existe, y el sistema creeria
    que puede cruzar una capa que nunca va a poder descargar.
    """
    resultado = interpretar_sondeo(
        "WFS", 200,
        b'<?xml version="1.0"?><ServiceExceptionReport version="1.3.0">'
        b"<ServiceException>missing parameters ['service']</ServiceException>"
        b"</ServiceExceptionReport>",
    )

    assert resultado.sirve_vectores is False
    assert "excepcion" in resultado.detalle.lower()


def test_un_arcgis_se_reconoce_porque_declara_sus_capas():
    resultado = interpretar_sondeo(
        "ArcGIS-REST", 200,
        b'{"currentVersion":11.1,"layers":[{"id":0,"name":"Montes"}]}',
    )

    assert resultado.sirve_vectores is True


def test_un_arcgis_sin_capas_no_sirve_de_nada():
    """Responde y es JSON valido, pero no hay ninguna capa que consultar."""
    resultado = interpretar_sondeo("ArcGIS-REST", 200, b'{"currentVersion":11.1}')

    assert resultado.sirve_vectores is False


def test_un_404_no_es_un_canal():
    assert interpretar_sondeo("WFS", 404, b"not found").sirve_vectores is False


@pytest.mark.db
def test_guarda_el_primer_canal_que_sirve_geometria(conn):
    """Encontrado uno bueno, no se siguen molestando los demás servidores."""
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE capas.servicio CASCADE")
        cur.execute(
            "INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, "
            "protocolo, estado) VALUES ('cant_montes', 'Cantabria', 'Cantabria', "
            "'montes_utilidad_publica', 'bloqueante', "
            "'https://geoservicios.cantabria.es/inspire/services/Montes/MapServer/WMSServer', "
            "'WMS', 'vivo')"
        )
    conn.commit()
    pedidas = []

    def _falsa(url, *a, **k):
        pedidas.append(url)
        return (200, b'{"currentVersion":11.1,"layers":[{"id":0,"name":"Montes"}]}')

    resumen = sondear_canales_vectoriales(conn, pedir=_falsa)

    assert resumen.con_canal == 1
    assert len(pedidas) == 1, "no se sigue sondeando despues de encontrar uno bueno"
    with conn.cursor() as cur:
        cur.execute("SELECT url_vectorial, protocolo_vectorial FROM capas.servicio")
        url, protocolo = cur.fetchone()
        assert url.endswith("/rest/services/Montes/MapServer")
        assert protocolo == "ArcGIS-REST"


@pytest.mark.db
def test_deja_escrito_que_un_servicio_NO_tiene_canal_vectorial(conn):
    """Un «no se encontró» tiene que constar tanto como un «sí».

    Si no queda escrito, en la siguiente pasada se vuelve a sondear lo mismo, y peor:
    nadie sabe que esa capa no se puede cruzar hasta que hace falta cruzarla.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE capas.servicio CASCADE")
        cur.execute(
            "INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, "
            "protocolo, estado) VALUES ('mudo', 'X', 'Madrid', 'carreteras', "
            "'informativo', 'https://ejemplo.es/mapa', 'WMS', 'vivo')"
        )
    conn.commit()

    resumen = sondear_canales_vectoriales(conn, pedir=lambda url, *a, **k: (404, b""))

    assert resumen.sin_canal == 1
    with conn.cursor() as cur:
        cur.execute("SELECT vectorial_estado, url_vectorial FROM capas.servicio")
        estado, url = cur.fetchone()
        assert estado == "sin_canal"
        assert url is None


def test_prueba_varias_versiones_de_wfs_porque_las_ides_no_hablan_todas_la_ultima():
    """Muchos servidores autonómicos solo implementan WFS 1.1.0 o 1.0.0.

    Pedirles 2.0.0 y darlos por muertos es descartar por la versión del protocolo un
    canal que existe y funciona.
    """
    pruebas = urls_de_prueba(Candidata("https://ejemplo.es/geoserver/wfs", "WFS"))

    assert any("version=2.0.0" in u for u in pruebas)
    assert any("version=1.1.0" in u for u in pruebas)
    assert all("request=GetCapabilities" in u for u in pruebas)


def test_a_un_arcgis_se_le_pregunta_en_su_idioma():
    """ArcGIS no entiende GetCapabilities: se le pide su descriptor en JSON."""
    pruebas = urls_de_prueba(Candidata("https://ejemplo.es/rest/services/X/MapServer", "ArcGIS-REST"))

    assert pruebas == ["https://ejemplo.es/rest/services/X/MapServer?f=json"]


@pytest.mark.db
def test_un_servicio_que_ya_era_vectorial_no_hace_falta_sondearlo(conn):
    """Su propia URL ES el canal: gastar una petición en confirmarlo sobra.

    Y si no queda marcado, el inventario de capas lo salta y se pierden justo los
    servicios que mejor funcionan, que son los que ya servían geometría.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE capas.servicio CASCADE")
        cur.execute(
            "INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, "
            "protocolo, estado) VALUES ('nativo', 'IEPNB', 'nacional', 'red_natura_2000', "
            "'bloqueante', 'https://iepnb.es/wfs', 'WFS', 'vivo')"
        )
    conn.commit()

    def _no_deberia_pedirse(url, protocolo):
        raise AssertionError(f"no habia que sondear {url}")

    sondear_canales_vectoriales(conn, pedir=_no_deberia_pedirse)

    with conn.cursor() as cur:
        cur.execute("SELECT vectorial_estado, url_vectorial, protocolo_vectorial "
                    "FROM capas.servicio WHERE id='nativo'")
        assert cur.fetchone() == ("con_canal", "https://iepnb.es/wfs", "WFS")
