"""De dónde viene cada dato del sistema y cuándo se actualizó por última vez.

Un motor que cruza red, normativa, códigos técnicos y capas territoriales solo vale lo que
valga el más viejo de sus datos. Si la capacidad es de este mes pero la normativa se
verificó hace dos años, el resultado parece igual de sólido y no lo es.

Este módulo responde tres preguntas que hay que poder hacerle a la plataforma en cualquier
momento: qué tengo, de cuándo es, y qué me falta.

Y una cuarta, que es la que evita que el motor se rompa: **si un dato no está, ¿puede el
usuario aportarlo?** Un criterio sin datos no debe desactivar el motor ni descartar media
España: debe avisar y dejar que quien sepa el valor lo ponga.
"""

import pytest

from grid_core.ingesta.registro import anotar_carga
from grid_core.migraciones import aplicar_esquema
from grid_core.calidad.procedencia import (
    enlazar_cargas_huerfanas, estado_de_los_datos, filas_sin_procedencia,
    fuentes_desactualizadas,
    resumen_de_frescura,
)

pytestmark = pytest.mark.db


def test_dice_de_donde_viene_cada_familia_de_datos():
    """Red, normativa, códigos de red y capas: las cuatro patas del motor."""
    estado = estado_de_los_datos()

    familias = {e["familia"] for e in estado}
    assert {"red", "juridico", "tecnico", "territorial"} <= familias


def test_cada_fuente_dice_cuando_se_actualizo():
    for e in estado_de_los_datos():
        assert "actualizado_en" in e


def test_cada_fuente_dice_cuantos_datos_tiene():
    """Una fuente registrada pero vacía es peor que una ausente: parece que está."""
    for e in estado_de_los_datos():
        assert e["filas"] is not None


def test_se_distingue_lo_que_se_actualiza_solo_de_lo_que_se_revisa_a_mano():
    """La capacidad llega cada mes; la normativa la verifica una persona leyendo el BOE."""
    estado = estado_de_los_datos()

    cadencias = {e["cadencia"] for e in estado}
    assert "mensual" in cadencias
    assert "manual" in cadencias


def test_se_puede_preguntar_que_esta_desactualizado():
    """Es la pregunta que evita presentar como fresco algo que lleva un año parado."""
    viejas = fuentes_desactualizadas(dias=0)

    assert isinstance(viejas, list)


def test_nada_deberia_estar_desactualizado_mas_de_dos_anios():
    """Si salta, no es un fallo del test: es que hay que ir a actualizar algo."""
    muy_viejas = fuentes_desactualizadas(dias=730)

    assert muy_viejas == [], f"fuentes sin tocar en dos años: {muy_viejas}"


def test_el_resumen_dice_cuantas_fuentes_hay_y_cuantas_vacias():
    resumen = resumen_de_frescura()

    assert resumen["fuentes"] > 0
    assert "vacias" in resumen


def test_una_fuente_vacia_se_marca_como_tal():
    """Superficie disponible está registrada y con cero filas: eso tiene que verse."""
    estado = estado_de_los_datos()

    vacias = [e for e in estado if e["filas"] == 0]
    for e in vacias:
        assert e["estado"] == "vacía"


def test_delata_las_filas_que_no_saben_de_que_carga_vienen(conn):
    """Saber que una tabla se actualizó no es saber de dónde salió cada fila.

    El registro de cargas guarda fichero, sha256 y fecha de cada ingesta, pero una fila
    que no apunta a su carga no se puede comparar contra el fichero oficial: no hay
    contra qué compararla. Y desde fuera se ve idéntica a una trazada.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad_rdt, red.nudo_rdt, red.carga CASCADE")
        cur.execute("INSERT INTO red.nudo_rdt (id, nombre) VALUES ('N 220', 'N')")
        carga = anotar_carga(
            conn, fuente="REE", periodo="2026-08", fichero="f.xlsx", sha256="abc",
            filas=1, estado="ok", servicio="rdt",
        )
        cur.execute(
            "INSERT INTO red.capacidad_rdt (nudo_id, periodo, servicio, carga_id) "
            "VALUES ('N 220', '2026-08', 'generacion', %s), "
            "       ('N 220', '2026-08', 'almacenamiento', NULL)",
            (carga,),
        )
    conn.commit()

    huecos = {h["tabla"]: h for h in filas_sin_procedencia(conn)}

    assert huecos["red.capacidad_rdt"]["total"] == 2
    assert huecos["red.capacidad_rdt"]["sin_carga"] == 1
    assert huecos["red.capacidad_rdt"]["trazadas_pct"] == 50.0


def test_enlaza_las_filas_huerfanas_con_la_carga_que_las_trajo(conn):
    """Las filas que entraron antes de que se guardara el enlace se pueden recuperar.

    Solo cuando la correspondencia es única: si de un periodo hay una sola carga buena,
    esas filas vinieron de ahí y es un hecho, no una suposición. Con dos cargas del mismo
    periodo no se puede saber cuál, y entonces no se toca.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad_rdt, red.zona_rdt, red.nudo_rdt, red.carga CASCADE")
        cur.execute("INSERT INTO red.nudo_rdt (id, nombre) VALUES ('N 220', 'N')")
        anotar_carga(conn, fuente="REE", periodo="2026-08", fichero="agosto.xlsx",
                     sha256="a", filas=1, estado="ok", servicio="rdt")
        # Dos cargas buenas para julio: no se puede saber de cuál vino la fila.
        anotar_carga(conn, fuente="REE", periodo="2026-07", fichero="julio.xlsx",
                     sha256="b", filas=1, estado="ok", servicio="rdt")
        anotar_carga(conn, fuente="REE", periodo="2026-07", fichero="julio-bis.xlsx",
                     sha256="c", filas=1, estado="ok", servicio="rdt")
        cur.execute(
            "INSERT INTO red.capacidad_rdt (nudo_id, periodo, servicio) VALUES "
            "('N 220', '2026-08', 'generacion'), ('N 220', '2026-07', 'generacion')"
        )
        cur.execute(
            "INSERT INTO red.zona_rdt (id, periodo, criterio) VALUES "
            "('Z1', '2026-08', 'estatico'), ('Z1', '2026-07', 'estatico')"
        )
    conn.commit()

    enlazadas = enlazar_cargas_huerfanas(conn)

    assert enlazadas["red.capacidad_rdt"] == 1
    assert enlazadas["red.zona_rdt"] == 1
    with conn.cursor() as cur:
        cur.execute("SELECT periodo FROM red.capacidad_rdt WHERE carga_id IS NULL")
        assert cur.fetchone()[0] == "2026-07"
        cur.execute("SELECT periodo FROM red.zona_rdt WHERE carga_id IS NULL")
        assert cur.fetchone()[0] == "2026-07"
