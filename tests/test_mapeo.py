from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv
from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio

FIXTURES = Path(__file__).parent / "fixtures"


def test_mapea_e_distribucion():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-299", "gen")], periodo="2026-08", servicio="gen")

    assert len(lote.subestaciones) == 12
    sub = lote.subestaciones[0]
    assert sub.id == "R1299_58038225_66"  # la tensión forma parte de la identidad
    assert sub.distribuidora == "R1-299"
    assert sub.provincia == "Almería"
    assert sub.municipio == "Roquetas de Mar"
    assert sub.nombre == "AGUADULC"
    assert sub.nudo_rdt_declarado == "BERJA 220"
    assert sub.tension_kv == 66


def test_mapea_ufd_con_sus_notas_al_pie():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-002", "gen")], periodo="2026-08", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.id == "R1002_2920200082_15"
    assert sub.provincia == "A Coruña"
    assert sub.nombre == "EIRIS"
    assert sub.nudo_rdt_declarado == "EIRIS 220"


def test_deduce_las_coordenadas():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-002", "gen")], periodo="2026-08", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.tiene_coordenadas is True
    assert 42.5 < sub.lat < 44.0


def test_extrae_la_capacidad_del_periodo():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-002", "gen")], periodo="2026-08", servicio="gen")

    cap = [c for c in lote.capacidades if c.entidad_id == "R1002_2920200082_15"][0]
    assert cap.periodo == "2026-08"
    assert cap.servicio == "gen"
    assert cap.disponible_mw == 10.88
    assert cap.ocupada_mw == 10.72
    assert cap.entidad_tipo == "rdd"


def test_limpia_el_prefijo_numerico_de_la_comunidad():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-299", "gen")], periodo="2026-08", servicio="gen")

    # El fichero trae "01 - Andalucía"
    assert lote.subestaciones[0].ccaa == "Andalucía"


def test_cuenta_las_filas_que_no_pudo_situar():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    for fila in filas:
        fila["coordenada_utm_x"] = "1"
        fila["coordenada_utm_y"] = "1"
    lote = filas_a_dominio(filas, MAPEOS[("R1-002", "gen")], periodo="2026-08", servicio="gen")

    assert lote.sin_ubicar == 12


def test_el_identificador_distingue_los_niveles_de_tension():
    """AGUADULC existe dos veces en la red real: a 20 kV y a 66 kV, con el MISMO código.

    Son puntos de conexión distintos, con capacidades distintas. Si el identificador
    ignora la tensión, la capacidad de una sobrescribe a la de la otra en silencio.
    Afecta a 5.173 de las 5.725 subestaciones del master, el 90%.
    """
    from grid_core.ingesta.mapeo import identificador

    assert identificador("R1-299", "58038225", 66) == "R1299_58038225_66"
    assert identificador("R1-299", "58038225", 20) == "R1299_58038225_20"
    assert identificador("R1-299", "58038225", 66) != identificador("R1-299", "58038225", 20)


def test_el_identificador_coincide_con_el_formato_del_master():
    """El master ya lo resolvía así. Generar la misma clave hace que casen sin traducción."""
    from grid_core.ingesta.mapeo import identificador

    assert identificador("R1-002", "2920200082", 15) == "R1002_2920200082_15"
    assert identificador("R1-005", "587", 132) == "R1005_587_132"
    # el master redondea las tensiones no enteras
    assert identificador("R1-299", "X", 13.2) == "R1299_X_13"


def test_sin_tension_conocida_no_inventa_sufijo():
    from grid_core.ingesta.mapeo import identificador

    assert identificador("R1-299", "58038225", None) == "R1299_58038225"


def test_las_filas_del_csv_generan_ids_por_tension():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS[("R1-299", "gen")], periodo="2026-08", servicio="gen")

    assert lote.subestaciones[0].id == "R1299_58038225_66"
