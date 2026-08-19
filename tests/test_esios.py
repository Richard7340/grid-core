"""Ingesta de los indicadores de e·sios, con las condiciones del token metidas en el código.

REE pone dos condiciones al emitir el token, y las dos se pueden incumplir sin mala fe:

    «no realice peticiones masivas, redundantes o innecesarias, tal como información ya
    descargada con anterioridad o información que se sabe que no se ha modificado, así
    como peticiones a indicadores inexistentes»

    «debe llevarse la información que devuelve la API a un servidor de su propiedad»

Un documento que las recuerde no sirve de nada el día que alguien lance un bucle. Así que
aquí no se cumplen por disciplina: se cumplen **por construcción**. El cliente lleva la
cuenta de lo que ya pidió y se niega a repetirlo, y comprueba contra el catálogo antes de
preguntar por un indicador. Si alguien quiere saltárselo, tiene que borrar el registro a
propósito.

Lo segundo ya lo cumple la arquitectura del proyecto: todo aterriza en PostGIS y el resto
del sistema lee de ahí, nunca de los servidores de REE.
"""

import pytest

from grid_core.mercado.esios import (
    IndicadorDesconocido,
    catalogo_local,
    cargar_catalogo,
    indicadores_que_buscan,
    rango_pendiente,
    registrar_descarga,
)

pytestmark = pytest.mark.db


# ---------------------------------------------------------------------------
# El catálogo, que se descarga UNA vez
# ---------------------------------------------------------------------------

def test_el_catalogo_se_lee_de_disco_sin_llamar_a_la_api():
    """Ya está descargado: volver a pedirlo sería una petición redundante."""
    indicadores = catalogo_local()

    assert len(indicadores) > 1000


def test_el_catalogo_se_carga_en_la_base(conn):
    resumen = cargar_catalogo(conn)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM mercado.indicador")
        assert cur.fetchone()[0] == resumen.indicadores


def test_se_pueden_buscar_indicadores_por_lo_que_miden(conn):
    """Para no tener que saberse 1.971 números de memoria."""
    cargar_catalogo(conn)

    hallados = indicadores_que_buscan(conn, "restricciones técnicas")

    assert hallados
    assert all("restricciones" in i["nombre"].lower() for i in hallados)


# ---------------------------------------------------------------------------
# No pedir lo que ya se tiene: la condición metida en el código
# ---------------------------------------------------------------------------

def test_la_primera_vez_hay_que_pedir_el_rango_entero(conn):
    cargar_catalogo(conn)

    pendiente = rango_pendiente(conn, indicador=701, desde="2026-01-01", hasta="2026-01-31")

    assert pendiente == ("2026-01-01", "2026-01-31")


def test_lo_ya_descargado_no_se_vuelve_a_pedir(conn):
    """La condición de REE, hecha código: pedirlo otra vez sería una petición redundante."""
    cargar_catalogo(conn)
    registrar_descarga(conn, indicador=701, desde="2026-01-01", hasta="2026-01-31", filas=744)

    assert rango_pendiente(conn, indicador=701, desde="2026-01-01", hasta="2026-01-31") is None


def test_si_solo_falta_un_trozo_se_pide_solo_ese_trozo(conn):
    """Pedir enero entero cuando ya se tiene medio también es redundante."""
    cargar_catalogo(conn)
    registrar_descarga(conn, indicador=701, desde="2026-01-01", hasta="2026-01-15", filas=360)

    pendiente = rango_pendiente(conn, indicador=701, desde="2026-01-01", hasta="2026-01-31")

    assert pendiente == ("2026-01-16", "2026-01-31")


def test_un_indicador_que_no_existe_no_se_pide_nunca(conn):
    """REE lo prohíbe expresamente, y además la respuesta no serviría de nada."""
    cargar_catalogo(conn)

    with pytest.raises(IndicadorDesconocido):
        rango_pendiente(conn, indicador=99999999, desde="2026-01-01", hasta="2026-01-31")


def test_queda_registrado_cuando_se_pidio_cada_cosa(conn):
    """Sin eso no se puede saber si un dato es de hoy o de hace un año."""
    cargar_catalogo(conn)
    registrar_descarga(conn, indicador=701, desde="2026-01-01", hasta="2026-01-31", filas=744)

    with conn.cursor() as cur:
        cur.execute("SELECT pedido_en FROM mercado.descarga_esios WHERE indicador = 701")
        assert cur.fetchone()[0] is not None


# ---------------------------------------------------------------------------
# Lo que hace valioso el dato: que es LOCACIONAL
# ---------------------------------------------------------------------------

def test_los_valores_guardan_donde_pasaron_no_solo_cuando(conn):
    """Las restricciones técnicas son locacionales, y ahí está su valor para un BESS.

    Un precio medio nacional no dice nada sobre si merece la pena poner baterías en un
    nudo concreto. Perder la dimensión geográfica al ingerir tiraría justo lo que
    distingue este dato de un precio de mercado cualquiera.
    """
    from grid_core.mercado.esios import guardar_valores

    guardar_valores(conn, indicador=701, valores=[
        {"datetime": "2026-01-01T00:00:00Z", "value": 12.5,
         "geo_id": 8741, "geo_name": "Península"},
    ])
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT geo_id, geo_nombre FROM mercado.valor_indicador WHERE indicador = 701")
        geo_id, geo_nombre = cur.fetchone()

    assert geo_id == 8741
    assert geo_nombre == "Península"


def test_no_se_llama_a_la_api_si_no_falta_nada(conn):
    """La prueba de que la condición está en el código y no en la buena intención.

    Se le da un cliente que revienta si alguien lo usa. Si la descarga llamara a la API
    teniendo ya el dato, este test lo diría en vez de descubrirlo REE.
    """
    from grid_core.mercado.esios import descargar_serie

    cargar_catalogo(conn)
    registrar_descarga(conn, indicador=701, desde="2026-01-01", hasta="2026-01-31", filas=744)

    def cliente_que_no_debe_usarse(*args, **kwargs):
        raise AssertionError("se pidió a REE algo que ya estaba descargado")

    resumen = descargar_serie(
        conn, indicador=701, desde="2026-01-01", hasta="2026-01-31",
        pedir=cliente_que_no_debe_usarse,
    )

    assert resumen.pedidas == 0
    assert "ya" in resumen.motivo.lower()


def test_si_falta_un_trozo_se_pide_solo_ese_trozo(conn):
    """Y el cliente recibe exactamente el rango recortado, no el original."""
    from grid_core.mercado.esios import descargar_serie

    cargar_catalogo(conn)
    registrar_descarga(conn, indicador=701, desde="2026-01-01", hasta="2026-01-15", filas=360)

    pedido = {}

    def cliente(indicador, desde, hasta):
        pedido.update(indicador=indicador, desde=desde, hasta=hasta)
        return [{"datetime": "2026-01-20T00:00:00Z", "value": 3.3,
                 "geo_id": 8741, "geo_name": "Península"}]

    descargar_serie(conn, indicador=701, desde="2026-01-01", hasta="2026-01-31",
                    pedir=cliente)

    assert pedido["desde"] == "2026-01-16"


def test_lo_descargado_queda_registrado_para_no_repetirlo(conn):
    """El círculo se cierra: lo que se pide hoy no se vuelve a pedir mañana."""
    from grid_core.mercado.esios import descargar_serie

    cargar_catalogo(conn)

    def cliente(indicador, desde, hasta):
        return [{"datetime": "2026-03-01T00:00:00Z", "value": 1.0,
                 "geo_id": 8741, "geo_name": "Península"}]

    descargar_serie(conn, indicador=702, desde="2026-03-01", hasta="2026-03-02",
                    pedir=cliente)
    conn.commit()

    assert rango_pendiente(conn, indicador=702, desde="2026-03-01", hasta="2026-03-02") is None


def test_repetir_la_carga_no_duplica_valores(conn):
    """Una reingesta tiene que ser segura: si duplicara, las sumas saldrían al doble."""
    from grid_core.mercado.esios import guardar_valores

    fila = [{"datetime": "2026-01-01T00:00:00Z", "value": 12.5,
             "geo_id": 8741, "geo_name": "Península"}]
    guardar_valores(conn, indicador=701, valores=fila)
    guardar_valores(conn, indicador=701, valores=fila)
    conn.commit()

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM mercado.valor_indicador WHERE indicador = 701")
        assert cur.fetchone()[0] == 1
