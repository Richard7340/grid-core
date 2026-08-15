"""El catálogo de capas, guardado en la base.

El JSON es la fuente que se versiona en git y se lee a mano. La base es donde lo
consultan el mapa, el agente y cualquier otra cosa que se conecte, sin tener que leer un
fichero. Se sincroniza, no se edita: quien manda es el JSON.

Se guarda entero, incluidos los servicios caídos y las capas sin fuente pública, porque
lo que no consta se acaba dando por consultado.
"""

import pytest

from grid_core.capas.almacen import capas_para, sincronizar
from grid_core.capas.catalogo import Entrada
from grid_core.migraciones import aplicar_esquema


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE capas.servicio, capas.capa CASCADE")
    conn.commit()
    yield conn
    with conn.cursor() as cur:
        cur.execute("TRUNCATE capas.servicio, capas.capa CASCADE")
    conn.commit()


def _entrada(**cambios) -> Entrada:
    base = dict(
        id="cantabria_riesgos", organismo="Gobierno de Cantabria", ambito="Cantabria",
        tema="zonas_inundables", severidad="condicionante_alto",
        url="https://geoservicios.cantabria.es/Riesgos/MapServer/WMSServer",
        protocolo="WMS", estado="vivo", version="1.3.0",
        fuente_documental="https://territoriodecantabria.es",
        verificado_en="2026-08-15T18:00:00Z",
        capas=[
            {"nombre": "51", "titulo": "ARPSIs", "temas": ["zonas_inundables"]},
            {"nombre": "1", "titulo": "Radón", "temas": []},
        ],
    )
    base.update(cambios)
    return Entrada(**base)


@pytest.mark.db
def test_guarda_el_servicio_con_su_procedencia(bd):
    sincronizar(bd, [_entrada()])

    with bd.cursor() as cur:
        cur.execute("SELECT organismo, ambito, protocolo, estado, fuente_documental FROM capas.servicio")
        assert cur.fetchone() == (
            "Gobierno de Cantabria", "Cantabria", "WMS", "vivo",
            "https://territoriodecantabria.es",
        )


@pytest.mark.db
def test_guarda_cada_capa_con_los_temas_a_los_que_responde(bd):
    sincronizar(bd, [_entrada()])

    with bd.cursor() as cur:
        cur.execute("SELECT nombre, titulo, temas FROM capas.capa ORDER BY nombre")
        assert cur.fetchall() == [("1", "Radón", []), ("51", "ARPSIs", ["zonas_inundables"])]


@pytest.mark.db
def test_se_puede_preguntar_que_capa_usar_en_un_sitio(bd):
    """La consulta que hará el mapa: dame la capa de este tema para esta comunidad."""
    sincronizar(bd, [_entrada()])

    encontradas = capas_para(bd, "zonas_inundables", "Cantabria")

    assert len(encontradas) == 1
    assert encontradas[0]["capa"] == "51"
    assert encontradas[0]["url"].startswith("https://geoservicios.cantabria.es")


@pytest.mark.db
def test_las_capas_de_un_servicio_caido_no_se_ofrecen(bd):
    sincronizar(bd, [_entrada(estado="error", detalle="excepción del servicio")])

    assert capas_para(bd, "zonas_inundables", "Cantabria") == []


@pytest.mark.db
def test_un_servicio_caido_se_guarda_igual_con_su_motivo(bd):
    """Hace falta saber que se intentó y falló, no que no existe."""
    sincronizar(bd, [_entrada(estado="error", detalle="excepción del servicio")])

    with bd.cursor() as cur:
        cur.execute("SELECT estado, detalle FROM capas.servicio")
        assert cur.fetchone() == ("error", "excepción del servicio")


@pytest.mark.db
def test_sincronizar_dos_veces_no_duplica(bd):
    """El catálogo se refresca cada mes: tiene que poder correr una y otra vez."""
    sincronizar(bd, [_entrada()])
    sincronizar(bd, [_entrada(estado="error", detalle="se cayó")])

    with bd.cursor() as cur:
        cur.execute("SELECT count(*), max(estado) FROM capas.servicio")
        assert cur.fetchone() == (1, "error")
        cur.execute("SELECT count(*) FROM capas.capa")
        assert cur.fetchone()[0] == 2


@pytest.mark.db
def test_una_capa_que_desaparece_del_servicio_se_borra(bd):
    """Si la administración retira una capa, no puede quedarse aquí como fantasma."""
    sincronizar(bd, [_entrada()])
    sincronizar(bd, [_entrada(capas=[{"nombre": "51", "titulo": "ARPSIs", "temas": ["zonas_inundables"]}])])

    with bd.cursor() as cur:
        cur.execute("SELECT nombre FROM capas.capa")
        assert cur.fetchall() == [("51",)]


@pytest.mark.db
def test_una_capa_sin_fuente_publica_tambien_consta(bd):
    """Gasoductos: sin URL y sin capas, pero tiene que estar para que el informe pueda
    decir que ahí hace falta comprobación manual."""
    sincronizar(bd, [_entrada(
        id="gasoductos", url="", protocolo="", estado="sin_fuente_publica",
        tema="gasoductos", ambito="nacional", capas=[],
        detalle="Enagás solo tiene un portal B2B",
    )])

    with bd.cursor() as cur:
        cur.execute("SELECT id, estado FROM capas.servicio")
        assert cur.fetchone() == ("gasoductos", "sin_fuente_publica")
