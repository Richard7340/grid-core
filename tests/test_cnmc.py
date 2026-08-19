import json
from pathlib import Path

import pytest

from grid_core.comandos import cnmc as cnmc_mod
from grid_core.comandos.cnmc import guardar_gestor_cnmc, procesar_cnmc
from grid_core.migraciones import aplicar_esquema
from grid_core.ingesta.cnmc import GESTORES_SIN_WEB, descargar_gestor, url_consulta


def test_la_url_apunta_al_servicio_de_generacion():
    url = url_consulta("gen", "R1-001", 0)

    assert "Generacion_en_Distribucion" in url
    assert "R1-001" in url


def test_la_url_de_demanda_es_otro_servicio():
    assert "Demanda_en_Distribucion" in url_consulta("dem", "R1-001", 0)


def test_la_url_pagina():
    assert "resultOffset=2000" in url_consulta("gen", "R1-001", 2000)


def test_no_pide_geometria_porque_no_la_usamos():
    assert "returnGeometry=false" in url_consulta("gen", "R1-001", 0)


def test_sabemos_cuales_son_las_distribuidoras_sin_web():
    assert GESTORES_SIN_WEB == {"R1-001", "R1-005", "R1-008"}


def test_descargar_gestor_pagina_hasta_agotar_los_resultados(monkeypatch):
    """Simula dos páginas: una llena (2.000) y una parcial (500). Debe pedir las dos
    y sumar sus filas."""
    import json

    llamadas = []

    def _pagina_falsa(url, *a, **k):
        llamadas.append(url)
        if "resultOffset=0" in url:
            filas = [{"attributes": {"SUBESTACION": f"S{i}"}} for i in range(2000)]
        else:
            filas = [{"attributes": {"SUBESTACION": f"S{i}"}} for i in range(500)]
        return json.dumps({"features": filas}).encode("utf-8")

    monkeypatch.setattr("grid_core.ingesta.cnmc.descargar", _pagina_falsa)

    filas = descargar_gestor("R1-001")

    assert len(filas) == 2500
    assert len(llamadas) == 2


@pytest.mark.db
def test_lo_que_entra_por_la_cnmc_deja_constancia_de_que_su_fecha_es_INFERIDA(conn):
    """El servicio de la CNMC no publica de qué mes son sus datos: no hay campo ni tabla.

    El periodo se deduce comparando con una distribuidora que sí fecha sus ficheros. Eso
    es legítimo, pero tiene que constar: un dato fechado por deducción no vale lo mismo
    que uno fechado por su proveedor, y en la base se ven idénticos.

    Es la vía por la que entran i-DE, Viesgo y E-Redes, las tres que no publican CSV, o
    sea 13.162 filas que hasta ahora no sabían de dónde venían.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.carga CASCADE")
    conn.commit()
    datos = json.loads((Path(__file__).parent / "fixtures" / "cnmc_muestra.json").read_text())
    crudas = [f["attributes"] for f in datos["features"]]

    guardadas = guardar_gestor_cnmc(
        conn, filas_crudas=crudas, gestor="R1-005", periodo="2026-08", servicio="gen"
    )

    assert guardadas > 0
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad WHERE carga_id IS NULL")
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT fuente, fichero, incidencias FROM red.carga")
        fuente, fichero, incidencias = cur.fetchone()
        assert fuente == "R1-005"
        assert "cnmc" in fichero.lower()
        assert any("inferid" in i.lower() for i in incidencias)


@pytest.mark.db
def test_un_periodo_ya_cargado_se_sigue_contrastando_contra_la_fuente(conn, monkeypatch):
    """Si el dato ya está, no hay que volver a meterlo, pero sí hay que comprobarlo.

    El flujo hacía `continue` al ver el periodo cargado y se saltaba el contraste, así
    que un dato solo se verificaba contra el oficial la primera vez y nunca más. Un dato
    que no se vuelve a mirar es un dato del que se deja de saber si sigue siendo cierto.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.carga CASCADE")
    conn.commit()
    datos = json.loads((Path(__file__).parent / "fixtures" / "cnmc_muestra.json").read_text())
    crudas = [f["attributes"] for f in datos["features"]]
    monkeypatch.setattr(
        "grid_core.comandos.cnmc.descargar_gestor", lambda gestor, servicio="gen": crudas
    )
    guardar_gestor_cnmc(conn, filas_crudas=crudas, gestor="R1-005",
                        periodo="2026-08", servicio="gen")

    contrastes = []
    contrastar_real = cnmc_mod.contrastar
    monkeypatch.setattr(
        "grid_core.comandos.cnmc.contrastar",
        lambda *a, **k: (contrastes.append(a[2]), contrastar_real(*a, **k))[1],
    )

    resumenes = procesar_cnmc(conn, gestor="R1-005", periodo="2026-08", servicio="gen")

    assert resumenes[0].estado == "ya_cargado"
    assert contrastes == ["R1-005"], "un periodo ya cargado tiene que seguir verificándose"
