from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv
from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio

FIXTURES = Path(__file__).parent / "fixtures"


def test_mapea_e_distribucion():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-299"], periodo="2026-08", servicio="gen")

    assert len(lote.subestaciones) == 12
    sub = lote.subestaciones[0]
    assert sub.id == "R1299_58038225"
    assert sub.distribuidora == "R1-299"
    assert sub.provincia == "Almería"
    assert sub.municipio == "Roquetas de Mar"
    assert sub.nombre == "AGUADULC"
    assert sub.nudo_rdt_declarado == "BERJA 220"
    assert sub.tension_kv == 66


def test_mapea_ufd_con_sus_notas_al_pie():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.id == "R1002_2920200082"
    assert sub.provincia == "A Coruña"
    assert sub.nombre == "EIRIS"
    assert sub.nudo_rdt_declarado == "EIRIS 220"


def test_deduce_las_coordenadas():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.tiene_coordenadas is True
    assert 42.5 < sub.lat < 44.0


def test_extrae_la_capacidad_del_periodo():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    cap = [c for c in lote.capacidades if c.entidad_id == "R1002_2920200082"][0]
    assert cap.periodo == "2026-08"
    assert cap.servicio == "gen"
    assert cap.disponible_mw == 10.88
    assert cap.ocupada_mw == 10.72
    assert cap.entidad_tipo == "rdd"


def test_limpia_el_prefijo_numerico_de_la_comunidad():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-299"], periodo="2026-08", servicio="gen")

    # El fichero trae "01 - Andalucía"
    assert lote.subestaciones[0].ccaa == "Andalucía"


def test_cuenta_las_filas_que_no_pudo_situar():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    for fila in filas:
        fila["coordenada_utm_x"] = "1"
        fila["coordenada_utm_y"] = "1"
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    assert lote.sin_ubicar == 12
