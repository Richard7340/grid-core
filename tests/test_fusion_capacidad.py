"""Fundir dos series de capacidad sin tocar el histórico que ya tiene el destino.

El problema es real y tiene fecha: la torre lleva doce meses de capacidad de las cinco
distribuidoras y el Mac lleva menos, pero cada instalación tiene periodos que la otra no.
Juntarlas no es copiar una encima de otra: el histórico es INMUTABLE por diseño, así que
lo único legítimo es AÑADIR las claves que faltan y dejar intacto lo que ya está.

Lo que se prueba aquí es esa promesa, y sobre todo el modo en que puede romperse sin hacer
ruido: que una fila existente cambie de valor durante la fusión. Por eso planear y aplicar
son dos funciones distintas: se puede mirar el plan entero antes de que pase nada.
"""

from decimal import Decimal

import psycopg
import pytest

from grid_core.consolidacion.fusion_capacidad import (
    FusionConConflictos,
    aplicar_fusion,
    planear_fusion,
)
from grid_core.dominio import Capacidad, CapacidadRdt, NudoRdt
from grid_core.ingesta.registro import anotar_carga
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_capacidad, guardar_capacidad_rdt, guardar_nudos

pytestmark = pytest.mark.db

# El origen es una segunda base de PRUEBAS, nunca la de trabajo: la fusión se ensaya
# entre dos copias desechables. La viva se toca solo cuando lo decide una persona.
BASE_ORIGEN = "postgresql://gridcore:gridcore@localhost:5434/gridcore_test_origen"

SQL_LIMPIAR_ORIGEN = """
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables
               WHERE table_schema = 'red' AND table_name = 'capacidad') THEN
        TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga,
                 red.zona_rdt, red.nudo_zona CASCADE;
    END IF;
END $$;
"""


@pytest.fixture
def origen(base_de_pruebas):
    """La instalación de la que se copia, en una base aparte y vacía."""
    with psycopg.connect(
        "postgresql://gridcore:gridcore@localhost:5434/gridcore_test", autocommit=True
    ) as admin, admin.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = 'gridcore_test_origen'")
        if cur.fetchone() is None:
            cur.execute("CREATE DATABASE gridcore_test_origen")

    with psycopg.connect(BASE_ORIGEN) as c:
        aplicar_esquema(c)
        with c.cursor() as cur:
            cur.execute(SQL_LIMPIAR_ORIGEN)
        c.commit()
        yield c


@pytest.fixture
def destino(conn):
    """La instalación que manda: la que ya tiene el histórico largo."""
    aplicar_esquema(conn)
    return conn


def _carga(conn, periodo, servicio="gen", fichero="ide-2026-01.xlsx", sha="aaa"):
    return anotar_carga(
        conn, fuente="i-DE", periodo=periodo, servicio=servicio, fichero=fichero,
        sha256=sha, filas=1, estado="ok",
    )


def _capacidad(entidad_id="SUB-1", periodo="2026-01", servicio="gen", disponible=10.0):
    return Capacidad(
        entidad_id=entidad_id, entidad_tipo="rdd", periodo=periodo,
        servicio=servicio, disponible_mw=disponible,
    )


def _filas_de_capacidad(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT entidad_id, periodo, servicio, disponible_mw "
            "FROM red.capacidad ORDER BY entidad_id, periodo, servicio"
        )
        return cur.fetchall()


def test_el_plan_dice_que_periodos_tiene_el_origen_y_le_faltan_al_destino(origen, destino):
    """El caso que motiva el módulo: un mes que está en una instalación y no en la otra."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-01"), _capacidad(periodo="2026-02")],
                      carga_id=_carga(origen, "2026-02"))
    guardar_capacidad(destino, [_capacidad(periodo="2026-01")],
                      carga_id=_carga(destino, "2026-01"))

    plan = planear_fusion(origen, destino)

    claves = {(f["entidad_id"], f["periodo"], f["servicio"]) for f in plan.capacidad}
    assert claves == {("SUB-1", "2026-02", "gen")}


def test_planear_no_escribe_nada_en_el_destino(origen, destino):
    """Planear es mirar. Que no escriba es la razón de que existan dos funciones."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-02")],
                      carga_id=_carga(origen, "2026-02"))
    antes = _filas_de_capacidad(destino)

    planear_fusion(origen, destino)

    assert _filas_de_capacidad(destino) == antes


def test_una_clave_con_valores_distintos_en_las_dos_es_un_conflicto_que_se_reporta(
    origen, destino
):
    """Ni se copia ni se resuelve sola: se cuenta. Dos instalaciones que discrepan sobre
    un mes ya cerrado es una noticia, y decidirlo automáticamente sería inventar."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-01", disponible=99.0)],
                      carga_id=_carga(origen, "2026-01"))
    guardar_capacidad(destino, [_capacidad(periodo="2026-01", disponible=10.0)],
                      carga_id=_carga(destino, "2026-01"))

    plan = planear_fusion(origen, destino)

    assert plan.capacidad == []
    assert len(plan.conflictos) == 1
    conflicto = plan.conflictos[0]
    assert conflicto.tabla == "red.capacidad"
    assert conflicto.clave == ("SUB-1", "rdd", "2026-01", "gen", "")
    assert "disponible_mw" in conflicto.diferencias


def test_la_misma_fila_en_las_dos_no_es_conflicto_ni_se_vuelve_a_anadir(origen, destino):
    """Lo normal cuando las dos vienen del mismo fichero mensual: coinciden y no pasa nada."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-01")],
                      carga_id=_carga(origen, "2026-01"))
    guardar_capacidad(destino, [_capacidad(periodo="2026-01")],
                      carga_id=_carga(destino, "2026-01"))

    plan = planear_fusion(origen, destino)

    assert plan.capacidad == []
    assert plan.conflictos == []


def _nudo(id="NUDO-1"):
    return NudoRdt(id=id, nombre=f"Nudo {id}")


def _capacidad_rdt(nudo_id="NUDO-1", periodo="2026-01", servicio="generacion", margen=50.0):
    return CapacidadRdt(nudo_id=nudo_id, periodo=periodo, servicio=servicio,
                        margen_mges_mw=margen)


def test_la_capacidad_de_transporte_se_compara_por_su_propia_clave(origen, destino):
    """`red.capacidad_rdt` va por (nudo, periodo, servicio), y sus servicios ni siquiera se
    llaman igual que los de distribución: generación y almacenamiento, no gen y dem."""
    guardar_nudos(origen, [_nudo()])
    guardar_nudos(destino, [_nudo()])
    guardar_capacidad_rdt(origen, [_capacidad_rdt(servicio="generacion"),
                                   _capacidad_rdt(servicio="almacenamiento")],
                          carga_id=_carga(origen, "2026-01", servicio="rdt"))
    guardar_capacidad_rdt(destino, [_capacidad_rdt(servicio="generacion")],
                          carga_id=_carga(destino, "2026-01", servicio="rdt"))

    plan = planear_fusion(origen, destino)

    assert [(f["nudo_id"], f["periodo"], f["servicio"]) for f in plan.capacidad_rdt] == [
        ("NUDO-1", "2026-01", "almacenamiento")
    ]


def test_la_capacidad_de_un_nudo_que_el_destino_no_conoce_se_aparta_y_se_dice(
    origen, destino
):
    """La clave ajena la rechazaría en el último momento y se llevaría por delante la
    fusión entera. Peor todavía sería tragársela: se perdería el dato sin que nadie lo
    supiera, que es el modo de fallo que más veces ha mordido en este repositorio."""
    guardar_nudos(origen, [_nudo("NUDO-SOLO-ORIGEN")])
    guardar_capacidad_rdt(origen, [_capacidad_rdt(nudo_id="NUDO-SOLO-ORIGEN")],
                          carga_id=_carga(origen, "2026-01", servicio="rdt"))

    plan = planear_fusion(origen, destino)

    assert plan.capacidad_rdt == []
    assert [f["nudo_id"] for f in plan.sin_nudo_en_destino] == ["NUDO-SOLO-ORIGEN"]


def test_aplicar_anade_lo_que_falta_y_no_toca_ni_un_valor_de_lo_que_ya_estaba(
    origen, destino
):
    """La promesa entera del módulo, en un solo test: el mes nuevo entra y el mes viejo
    se queda exactamente como estaba, aunque el origen diga otra cosa de él."""
    guardar_capacidad(
        origen,
        [_capacidad(periodo="2026-01", disponible=99.0),
         _capacidad(periodo="2026-02", disponible=77.0)],
        carga_id=_carga(origen, "2026-02", fichero="ide-2026-02.xlsx", sha="bbb"),
    )
    guardar_capacidad(destino, [_capacidad(periodo="2026-01", disponible=10.0)],
                      carga_id=_carga(destino, "2026-01"))
    plan = planear_fusion(origen, destino)

    aplicar_fusion(destino, plan, aun_con_conflictos=True)

    assert _filas_de_capacidad(destino) == [
        ("SUB-1", "2026-01", "gen", Decimal("10")),
        ("SUB-1", "2026-02", "gen", Decimal("77")),
    ]


def test_un_conflicto_frena_la_aplicacion_salvo_que_se_diga_a_proposito(origen, destino):
    """Que las dos copias discrepen sobre un mes cerrado no es un detalle que se pase por
    encima al vuelo: hay que decir que se ha visto y que aun así se quiere seguir."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-01", disponible=99.0)],
                      carga_id=_carga(origen, "2026-01"))
    guardar_capacidad(destino, [_capacidad(periodo="2026-01", disponible=10.0)],
                      carga_id=_carga(destino, "2026-01"))
    plan = planear_fusion(origen, destino)

    with pytest.raises(FusionConConflictos):
        aplicar_fusion(destino, plan)


def test_aplicar_dos_veces_el_mismo_plan_no_duplica_ni_reescribe(origen, destino):
    """Una fusión interrumpida a la mitad se reintenta sin miedo. Y por dentro se inserta
    con ON CONFLICT DO NOTHING, así que ni siquiera un plan viejo puede pisar un valor."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-02", disponible=77.0)],
                      carga_id=_carga(origen, "2026-02", fichero="ide-2026-02.xlsx", sha="bbb"))
    plan = planear_fusion(origen, destino)

    primera = aplicar_fusion(destino, plan)
    segunda = aplicar_fusion(destino, plan)

    assert primera.capacidad == 1
    assert segunda.capacidad == 0
    assert _filas_de_capacidad(destino) == [("SUB-1", "2026-02", "gen", Decimal("77"))]


def test_la_fila_que_se_anade_sigue_sabiendo_de_que_fichero_salio(origen, destino):
    """El `carga_id` del origen no vale en el destino: es un `bigserial` de cada base. Lo
    que se conserva es la carga misma, con su fichero y su huella, y la fila apunta a ella.
    Sin esto la fusión rompería la procedencia justo en las filas que ella misma añade."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-02")],
                      carga_id=_carga(origen, "2026-02", fichero="ide-2026-02.xlsx", sha="bbb"))
    plan = planear_fusion(origen, destino)

    aplicar_fusion(destino, plan)

    with destino.cursor() as cur:
        cur.execute(
            "SELECT c.fuente, c.fichero, c.sha256, c.periodo FROM red.capacidad cap "
            "JOIN red.carga c ON c.id = cap.carga_id WHERE cap.periodo = %s",
            ("2026-02",),
        )
        assert cur.fetchall() == [("i-DE", "ide-2026-02.xlsx", "bbb", "2026-02")]


def test_una_columna_que_solo_tiene_una_de_las_dos_bases_se_dice_y_no_frena_la_fusion(
    origen, destino
):
    """Las dos instalaciones llevan meses evolucionando por separado, así que sus esquemas
    pueden no coincidir. Comparando solo las columnas comunes, una fila con una columna de
    más no se toma por distinta; y que esa columna existe se cuenta, porque su dato es lo
    único que la fusión no puede traer."""
    with origen.cursor() as cur:
        cur.execute("ALTER TABLE red.capacidad ADD COLUMN ensayo_solo_origen text")
    origen.commit()
    try:
        guardar_capacidad(origen, [_capacidad(periodo="2026-02")],
                          carga_id=_carga(origen, "2026-02"))

        plan = planear_fusion(origen, destino)

        assert plan.columnas_solo_en_origen == ["ensayo_solo_origen"]
        assert len(plan.capacidad) == 1
        assert "ensayo_solo_origen" not in plan.capacidad[0]
    finally:
        with origen.cursor() as cur:
            cur.execute("ALTER TABLE red.capacidad DROP COLUMN ensayo_solo_origen")
        origen.commit()


def test_el_plan_se_resume_en_una_linea_legible_antes_de_aplicarlo(origen, destino):
    """Nadie va a leer 60.000 filas: lo que se mira antes de dar el sí es esto."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-02"), _capacidad(periodo="2026-03")],
                      carga_id=_carga(origen, "2026-03"))

    resumen = planear_fusion(origen, destino).resumen()

    assert resumen["capacidad"] == 2
    assert resumen["conflictos"] == 0
    assert resumen["periodos"] == ["2026-02", "2026-03"]


def test_una_fila_sin_procedencia_tambien_se_puede_traer(origen, destino):
    """No todas las filas del histórico saben de qué fichero salieron: la trazabilidad se
    reconstruyó a posteriori y no llegó al 100%. Que le falte el `carga_id` no es motivo
    para dejar el dato fuera, ni para inventarle un origen que no se conoce."""
    guardar_capacidad(origen, [_capacidad(periodo="2026-02")], carga_id=None)
    plan = planear_fusion(origen, destino)

    resultado = aplicar_fusion(destino, plan)

    assert resultado.capacidad == 1
    with destino.cursor() as cur:
        cur.execute("SELECT carga_id FROM red.capacidad WHERE periodo = '2026-02'")
        assert cur.fetchall() == [(None,)]
