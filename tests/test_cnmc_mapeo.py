import json
from pathlib import Path

from grid_core.ingesta.cnmc import filas_a_texto
from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio

FIXTURES = Path(__file__).parent / "fixtures"


def _filas_muestra() -> list[dict]:
    datos = json.loads((FIXTURES / "cnmc_muestra.json").read_text())
    return [f["attributes"] for f in datos["features"]]


def test_hay_mapeo_de_generacion_y_demanda_para_la_cnmc():
    assert ("CNMC", "gen") in MAPEOS
    assert ("CNMC", "dem") in MAPEOS


def test_lee_las_filas_de_la_cnmc():
    filas = filas_a_texto(_filas_muestra())
    lote = filas_a_dominio(filas, MAPEOS[("CNMC", "gen")], periodo="2026-07", servicio="gen")

    assert len(lote.subestaciones) == 8
    sub = lote.subestaciones[0]
    assert sub.distribuidora == "R1-299"
    assert sub.provincia == "Almería"
    assert sub.municipio == "Roquetas de Mar"
    assert sub.tension_kv == 66


def test_el_id_se_construye_con_el_nombre_porque_la_cnmc_no_trae_codigo():
    """SUBESTACION es el nombre, no el código. Genera un id distinto del que ya tenemos
    (R1299_AGUADULC_66 en vez de R1299_58038225_66) y eso es correcto: la reconciliación
    por nombre es la que empareja."""
    filas = filas_a_texto(_filas_muestra())
    lote = filas_a_dominio(filas, MAPEOS[("CNMC", "gen")], periodo="2026-07", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.nombre == "AGUADULC"
    assert sub.codigo == "AGUADULC"
    assert sub.id == "R1299_AGUADULC_66"


def test_saca_la_capacidad_ocupada():
    filas = filas_a_texto(_filas_muestra())
    lote = filas_a_dominio(filas, MAPEOS[("CNMC", "gen")], periodo="2026-07", servicio="gen")

    # segunda fila de la muestra: AGUADULC a 20 kV, ocupada 0.59 MW
    cap = [c for c in lote.capacidades if c.entidad_id == "R1299_AGUADULC_20"][0]
    assert cap.ocupada_mw == 0.59
    assert cap.entidad_tipo == "rdd"
    assert cap.servicio == "gen"


def test_deduce_las_coordenadas_de_la_cnmc():
    filas = filas_a_texto(_filas_muestra())
    lote = filas_a_dominio(filas, MAPEOS[("CNMC", "gen")], periodo="2026-07", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.tiene_coordenadas is True
    assert 36.0 < sub.lat < 37.5
