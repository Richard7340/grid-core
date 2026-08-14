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
