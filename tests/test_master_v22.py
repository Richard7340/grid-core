from pathlib import Path

from grid_core.origen.master_v22 import leer_master

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"


def test_lee_las_subestaciones():
    lote = leer_master(FIXTURE)

    assert len(lote.subestaciones) == 3
    primera = lote.subestaciones[0]
    assert primera.id == "R1001_25740000"
    assert primera.distribuidora == "R1-001"
    assert primera.nombre == "AIALA"
    assert primera.nudo_rdt_id == "AIALA 220"
    assert primera.lat == 43.083669


def test_conserva_la_utm_de_la_que_no_tiene_wgs84():
    lote = leer_master(FIXTURE)
    sin_coords = [s for s in lote.subestaciones if s.id == "R1299_SINCOORD"][0]

    assert sin_coords.tiene_coordenadas is False
    assert sin_coords.utm_x == 300000.0
    assert sin_coords.huso_utm == 30


def test_lee_los_nudos_de_transporte():
    lote = leer_master(FIXTURE)

    assert len(lote.nudos) == 3
    assert lote.nudos[0].id == "AIALA 220"
    assert lote.nudos[0].tension_kv == 220


def test_extrae_la_capacidad_del_esquema_v22():
    lote = leer_master(FIXTURE)
    gen = [c for c in lote.capacidades
           if c.entidad_id == "R1001_25740000" and c.servicio == "gen"]

    assert len(gen) == 1
    assert gen[0].periodo == "2025-12"
    assert gen[0].ocupada_mw == 90.18
    assert gen[0].entidad_tipo == "rdd"


def test_mapea_solicitudes_pendientes_a_pendientes_mw():
    lote = leer_master(FIXTURE)
    dem = [c for c in lote.capacidades
           if c.entidad_id == "R1001_25740000" and c.servicio == "dem"][0]

    assert dem.pendientes_mw == 1.5


FIXTURE_NUDO_REE = Path(__file__).parent / "fixtures" / "master_v22_nudo_ree.json"


def test_lee_la_capacidad_de_transporte_en_su_propio_esquema():
    """Los nudos de REE traen un esquema propio (capacidad[periodo][servicio] con
    mges/mpe, margen_total y criterio limitante) que ahora sí se interpreta, en sus
    propios términos, sin traducirlo al modelo de las distribuidoras."""
    lote = leer_master(FIXTURE_NUDO_REE)

    assert lote.capacidades == []
    assert len(lote.capacidades_rdt) == 2
    assert lote.nudos_con_capacidad_no_interpretada == 0


def test_lee_la_ubicacion_del_nudo_de_transporte():
    lote = leer_master(FIXTURE)
    aiala = [n for n in lote.nudos if n.id == "AIALA 220"][0]

    assert aiala.tiene_coordenadas is True
    assert aiala.lat == 43.083669
    assert aiala.lon == -3.011056


def test_conserva_de_donde_sale_la_coordenada_del_nudo():
    """Una coordenada sin procedencia no se puede auditar contra la fuente oficial."""
    lote = leer_master(FIXTURE)
    aiala = [n for n in lote.nudos if n.id == "AIALA 220"][0]

    assert aiala.coord_origen == "gridkit"
    assert aiala.coord_muestras == 1


def test_un_centroide_de_muchas_subestaciones_no_es_un_punto_del_nudo():
    """rdd_centroid_88 es el promedio de 88 subestaciones: puede caer a decenas de km.

    Dibujar un círculo de 5 km ahí no señala el nudo, señala el centro de masas de una
    provincia. El dato se guarda, pero marcado, para que nadie lo use como si fuera la
    posición de la subestación.
    """
    lote = leer_master(FIXTURE)
    promediado = [n for n in lote.nudos if n.id == "PROMEDIADO 400"][0]

    assert promediado.coord_origen == "centroide_rdd"
    assert promediado.coord_muestras == 88
    assert promediado.coordenada_es_puntual is False


def test_lee_las_subestaciones_que_cada_nudo_declara_colgando_de_el():
    """El enlace subestación→nudo viene declarado por los dos lados, y no siempre igual.

    Sin este lado, la cadena "esta subestación cuelga de este nudo, que tiene X MW
    libres" se queda rota para la mayoría de la red.
    """
    lote = leer_master(FIXTURE)

    assert lote.nudo_de_subestacion["R1299_SINCOORD"] == "AIALA 220"


def test_una_subestacion_que_reclaman_dos_nudos_no_se_asigna_a_ninguno():
    """AIALA 220 y PROMEDIADO 400 reclaman las dos a R1001_AMBIGUA.

    Guardarlo en un diccionario dejaba ganar al último leído, sin que nadie se enterase:
    el enlace habría dependido del orden del fichero. Si dos nudos la reclaman, el dato
    no permite decidir, y lo que no se puede decidir no se inventa.
    """
    lote = leer_master(FIXTURE)

    assert "R1001_AMBIGUA" not in lote.nudo_de_subestacion
    assert "R1001_AMBIGUA" in lote.subestaciones_reclamadas_por_varios


def test_saca_la_tension_del_nombre_cuando_el_nudo_no_la_trae():
    """REE nombra sus nudos «SITIO 220»: la tensión va en el nombre, no en un campo.

    Sin ella no se puede aplicar ningún umbral de los códigos de red, que se escalonan
    justamente por tensión y potencia.
    """
    lote = leer_master(FIXTURE)
    promediado = [n for n in lote.nudos if n.id == "PROMEDIADO 400"][0]

    assert promediado.tension_kv == 400


def test_no_confunde_un_numero_cualquiera_del_nombre_con_una_tension():
    """«PARQUE 7» no es un nudo de 7 kV: esa tensión no existe en la red de transporte.

    Inventar una tensión es peor que no tenerla: una tensión falsa pasa los umbrales
    sin que nadie la revise, y un hueco se ve.
    """
    lote = leer_master(FIXTURE)
    parque = [n for n in lote.nudos if n.id == "PARQUE 7"][0]

    assert parque.tension_kv is None
