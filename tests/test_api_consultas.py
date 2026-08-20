"""La fachada que va a leer una IA, y la honestidad que tiene que sobrevivir al viaje.

Esta capa no calcula nada: envuelve el núcleo y lo serializa. Su único trabajo propio es
que nada se pierda por el camino, y lo que más fácil se pierde es justo lo que más importa:
el aviso de que algo NO SE HA MIRADO.

Un JSON que dice `capas_que_tocan: []` sin más lo va a leer cualquier modelo como «no hay
restricciones». Si en realidad significa «no hay capas cargadas de esa zona», alguien puede
comprar suelo por un hueco de datos. Por eso la mitad de estos tests no comprueban cifras,
sino que la duda llega intacta al otro lado.
"""

import json

import pytest

from grid_core.api.consultas import (
    evaluar_punto,
    ficha_de_parcela,
    red_cerca_de,
    tramitacion_de,
    unir_avisos,
)
from grid_core.dominio import CapacidadRdt, NudoRdt, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import (
    guardar_capacidad_rdt,
    guardar_nudos,
    guardar_subestaciones,
)

pytestmark = pytest.mark.db

# Un punto cualquiera de la meseta, y una subestación a un paso de él.
LAT, LON = 40.0, -3.0


@pytest.fixture
def red_sembrada(conn):
    """Un nudo con margen, materializado por una subestación que sí tiene coordenadas.

    Se vacían también `capas` y `catastro`: el fixture `conn` del conftest solo trunca las
    tablas de `red`, así que lo que un test escriba aquí sobrevive al siguiente y decide su
    resultado. Se aprendió en el sitio: un test de este mismo fichero dejó una capa cargada
    y el de al lado, que comprueba justo el caso «no hay capas», empezó a fallar sin que
    nadie hubiera tocado su código.
    """
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE capas.geometria, capas.servicio, catastro.edificio CASCADE")
    conn.commit()
    guardar_nudos(conn, [NudoRdt(id="N1", nombre="Nudo uno", tension_kv=400.0,
                                 ccaa="Castilla y León")])
    guardar_subestaciones(conn, [Subestacion(id="SUB-1", distribuidora="i-DE",
                                             nombre="Subestación uno", nudo_rdt_id="N1",
                                             lat=LAT + 0.01, lon=LON)])
    guardar_capacidad_rdt(conn, [CapacidadRdt(nudo_id="N1", periodo="2026-01",
                                              servicio="generacion",
                                              margen_mges_mw=123.5)])
    return conn


def test_devuelve_los_nudos_del_entorno_con_su_margen(red_sembrada):
    """La consulta que hará el mapa cada vez que alguien pinche en un sitio."""
    resultado = red_cerca_de(LAT, LON, radio_km=5, conn=red_sembrada)

    assert [n["nombre"] for n in resultado["nudos"]] == ["Nudo uno"]
    assert resultado["nudos"][0]["margen_mw"] == 123.5


def test_lo_que_sale_es_json_de_verdad(red_sembrada):
    """No basta con que sea un dict: tiene que atravesar `json.dumps` sin excusas. Un
    Decimal o un dataclass suelto revienta al serializar, y reventaría en el MCP, lejos
    de aquí y con menos contexto para entender por qué."""
    resultado = red_cerca_de(LAT, LON, radio_km=5, conn=red_sembrada)

    assert json.loads(json.dumps(resultado))["nudos"][0]["nombre"] == "Nudo uno"


def test_sin_capas_cargadas_lo_dice_en_un_campo_propio_y_no_solo_en_la_prosa(red_sembrada):
    """LO MÁS IMPORTANTE DEL CONECTOR. Una IA lee campos, no párrafos. Si la única señal de
    que no se ha mirado va dentro de un texto largo, se la va a saltar y va a presentar el
    silencio como ausencia de restricciones."""
    resultado = red_cerca_de(LAT, LON, radio_km=5, conn=red_sembrada)

    assert resultado["cobertura"]["capas_territoriales_consultadas"] is False
    assert "no se ha mirado" in resultado["cobertura"]["aviso"].lower()


def _sembrar_capa(conn, nombre="Reserva de la Biosfera", capa="protegidos",
                  lat=LAT, lon=LON):
    """Una capa territorial que contiene el punto, para el caso contrario.

    El `gid` sale del nombre porque es parte de la clave primaria: con uno fijo, el segundo
    sembrado del mismo test chocaba contra el primero. Y la CAPA se puede elegir porque el
    sistema cuenta `count(DISTINCT capa)`, no geometrías: sembrar dos polígonos de la misma
    capa no es «han llegado capas nuevas», y un test que lo creyera probaría otra cosa.
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, "
            "protocolo) VALUES ('svc', 'MITECO', 'nacional', 'espacios protegidos', "
            "'bloqueante', 'https://ejemplo', 'WFS') ON CONFLICT DO NOTHING"
        )
        cur.execute(
            "INSERT INTO capas.geometria (servicio_id, capa, gid, nombre, geom) "
            "VALUES ('svc', %s, %s, %s, "
            "ST_Multi(ST_Buffer(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 0.05)))",
            (capa, nombre, nombre, lon, lat),
        )
    conn.commit()


def test_con_capas_cargadas_la_bandera_se_levanta_y_dice_cual_toca(red_sembrada):
    """La otra mitad del test anterior. Una bandera que estuviera siempre en «no mirado»
    pasaría igual de desapercibida y sería igual de falsa, solo que hacia el otro lado."""
    _sembrar_capa(red_sembrada)

    resultado = red_cerca_de(LAT, LON, radio_km=5, conn=red_sembrada)

    assert resultado["cobertura"]["capas_territoriales_consultadas"] is True
    assert resultado["cobertura"]["capas_que_tocan"] == 1
    assert resultado["capas_que_tocan"][0]["nombre"] == "Reserva de la Biosfera"


# --- tramitacion_de -----------------------------------------------------------------


def test_devuelve_el_camino_hasta_rtb_con_sus_hitos_en_orden():
    """El tramo estatal se conoce siempre: el acceso lo regula el mismo real decreto en
    toda España, esté o no cargada la normativa de la comunidad."""
    resultado = tramitacion_de("Aragón", "FV", potencia_mw=50.0, tension_kv=132.0)

    ordenes = [h["orden"] for h in resultado["hitos"]]
    assert ordenes == sorted(ordenes)
    assert {h["ambito"] for h in resultado["hitos"]} == {"acceso_conexion", "autonomico"}
    assert json.loads(json.dumps(resultado))["comunidad"] == "Aragón"


def test_si_no_hay_normativa_de_esa_comunidad_el_camino_lo_dice_en_un_campo(
):
    """Sin este campo, el camino de una comunidad sin cargar se lee como si fueran TODOS
    los trámites que hay que hacer, cuando es solo el tramo estatal. Faltarían la
    autorización ambiental y la urbanística, que son las que marcan el calendario real."""
    resultado = tramitacion_de("Narnia", "FV")

    assert resultado["cobertura"]["tramo_autonomico_cargado"] is False
    assert "no" in resultado["cobertura"]["aviso"].lower()


def test_con_potencia_pero_sin_tension_dice_que_no_ha_podido_mirar_los_codigos_de_red():
    """La categoría de código de red depende de la potencia Y de la tensión del punto de
    conexión. Con una sola de las dos no se puede dictaminar, y callarlo dejaría un camino
    con pinta de completo al que le faltan las condiciones más caras."""
    resultado = tramitacion_de("Aragón", "FV", potencia_mw=50.0)

    assert resultado["condiciones"] is None
    assert "tensión" in resultado["cobertura"]["aviso"].lower()


def test_con_potencia_y_tension_trae_las_condiciones_que_pueden_bloquear():
    """Lo que de verdad decide si un proyecto sale: 93 condiciones bloqueantes repartidas
    por las comunidades, y las que impone el código de red según el tamaño."""
    resultado = tramitacion_de("La Rioja", "FV", potencia_mw=50.0, tension_kv=132.0)

    assert resultado["condiciones"]["categoria_red"] is not None
    gravedades = {a["gravedad"] for a in resultado["condiciones"]["avisos"]}
    assert gravedades


def test_una_comunidad_sin_normativa_no_revienta_al_pedir_condiciones():
    """`dictamen_de` levanta excepción a propósito cuando no tiene la ficha: un dictamen a
    medias que parezca completo es peor que ninguno. Pero esa decisión del núcleo no puede
    salir por el conector como un error sin explicación: se traduce a un «no lo sé»."""
    resultado = tramitacion_de("Narnia", "FV", potencia_mw=50.0, tension_kv=132.0)

    assert resultado["condiciones"] is None
    assert resultado["cobertura"]["tramo_autonomico_cargado"] is False


# --- ficha_de_parcela ---------------------------------------------------------------


def _sembrar_edificio(conn, referencia="REF-1", restringida=None, capas_al_calcular=None,
                      lat=LAT, lon=LON, radio_grados=0.0005):
    """Un edificio con cubierta real, calculada en geografía como hace el resto del sistema."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO catastro.edificio
                (referencia, municipio, uso, construida_m2, cubierta_m2, geom,
                 restringida_m2, capas_al_calcular, restriccion_calculada_en)
            SELECT %s, '03003', '3_industrial', 5000,
                   ST_Area(g::geography), g, %s, %s,
                   CASE WHEN %s::numeric IS NULL THEN NULL ELSE now() END
            FROM (SELECT ST_Buffer(ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s) AS g) AS p
            """,
            (referencia, restringida, capas_al_calcular, restringida, lon, lat, radio_grados),
        )
    conn.commit()


def test_la_ficha_de_una_parcela_trae_su_cubierta_y_su_municipio(red_sembrada):
    _sembrar_edificio(red_sembrada, restringida=0)

    ficha = ficha_de_parcela("REF-1", conn=red_sembrada)

    assert ficha["encontrada"] is True
    assert ficha["municipio"] == "03003"
    assert ficha["cubierta_m2"] > 0
    json.dumps(ficha)


def test_la_cubierta_y_la_construida_no_se_confunden(red_sembrada):
    """`construida_m2` es lo que declara Catastro y `cubierta_m2` es lo que ve el sol.
    Confundirlas duplica la potencia instalable de cualquier nave de dos plantas."""
    _sembrar_edificio(red_sembrada, restringida=0)

    ficha = ficha_de_parcela("REF-1", conn=red_sembrada)

    assert ficha["construida_m2"] == 5000
    assert ficha["cubierta_m2"] != ficha["construida_m2"]


def test_una_parcela_sin_restriccion_calculada_no_dice_que_este_libre(red_sembrada):
    """El caso más peligroso de todo el conector. Un NULL en `restringida_m2` significa que
    NADIE ha cruzado esa parcela con las capas de protección. Devolver la cubierta entera
    como aprovechable sería decirle a alguien que puede construir en un espacio protegido."""
    _sembrar_edificio(red_sembrada, restringida=None)

    ficha = ficha_de_parcela("REF-1", conn=red_sembrada)

    assert ficha["aprovechable_m2"] is None
    assert ficha["cobertura"]["restriccion_calculada"] is False
    assert "no se ha" in ficha["cobertura"]["aviso"].lower()


def test_con_la_restriccion_calculada_la_aprovechable_es_la_cubierta_menos_lo_protegido(
    red_sembrada
):
    _sembrar_edificio(red_sembrada, restringida=100, capas_al_calcular=1)
    _sembrar_capa(red_sembrada)

    ficha = ficha_de_parcela("REF-1", conn=red_sembrada)

    assert ficha["cobertura"]["restriccion_calculada"] is True
    assert round(ficha["aprovechable_m2"], 2) == round(ficha["cubierta_m2"] - 100, 2)


def test_si_han_llegado_capas_nuevas_desde_el_calculo_la_ficha_avisa(red_sembrada):
    """`capas_al_calcular` existe justo para esto: sin él, un dato viejo es indistinguible
    de uno fresco. Si hoy hay más capas que las que se cruzaron, la restricción sabe menos
    de lo que el sistema sabe ya."""
    _sembrar_edificio(red_sembrada, restringida=100, capas_al_calcular=1)
    _sembrar_capa(red_sembrada, nombre="Zona inundable", capa="inundables")
    _sembrar_capa(red_sembrada, nombre="Vía pecuaria", capa="pecuarias")

    ficha = ficha_de_parcela("REF-1", conn=red_sembrada)

    assert ficha["cobertura"]["capas_al_calcular"] == 1
    assert ficha["cobertura"]["calculo_al_dia"] is False


def test_una_referencia_que_no_existe_se_dice_sin_reventar(red_sembrada):
    """Una IA va a preguntar por referencias que se inventa o que copia mal. Un traceback
    no le sirve de nada; un «no la tengo» le dice exactamente qué hacer."""
    ficha = ficha_de_parcela("NO-EXISTE", conn=red_sembrada)

    assert ficha["encontrada"] is False
    assert ficha["referencia"] == "NO-EXISTE"


# --- evaluar_punto ------------------------------------------------------------------


def test_el_expediente_trae_la_potencia_que_cabe_segun_el_catastro(red_sembrada):
    _sembrar_edificio(red_sembrada, restringida=0, radio_grados=0.005)

    expediente = evaluar_punto(LAT, LON, tecnologia="FV", radio_km=30)

    assert expediente["superficie_implantable_ha"] > 0
    assert expediente["potencia_instalable_mw"] > 0
    json.dumps(expediente)


def test_no_devuelve_ni_un_euro_inventado_y_dice_quien_tiene_que_ponerlo(red_sembrada):
    """El sistema NO trae capex, opex ni horas equivalentes, y no los va a inventar. Una
    TIR fabricada saldría con el mismo aspecto que una respaldada y nadie las distinguiría.
    Lo que sí da es la lista concreta de lo que falta y de quién lo tiene."""
    _sembrar_edificio(red_sembrada, restringida=0, radio_grados=0.005)

    expediente = evaluar_punto(LAT, LON, tecnologia="FV", radio_km=30)

    assert expediente["tir"] is None
    datos = {h["dato"] for h in expediente["faltan_para_tir"]}
    assert "capex por MW" in datos
    assert all(h["quien"] and h["por_que"] for h in expediente["faltan_para_tir"])


def test_sin_catastro_en_la_zona_el_cero_no_se_lee_como_que_no_hay_sitio(red_sembrada):
    """Cero puede significar «no hay sitio» o «no lo hemos mirado», y confundirlos es el
    error de siempre. Aquí se separan en un campo, no solo en el texto."""
    expediente = evaluar_punto(LAT, LON, tecnologia="FV", radio_km=30)

    assert expediente["potencia_instalable_mw"] == 0
    assert expediente["cobertura"]["municipios_con_catastro"] == 0
    assert expediente["cobertura"]["superficie_mirada"] is False


def test_la_potencia_que_pregunta_el_usuario_no_se_confunde_con_la_que_cabe(red_sembrada):
    """Son dos números distintos y peligrosos de mezclar: uno es lo que quiere construir y
    otro lo que permite el suelo cargado. El dictamen jurídico va contra el primero, porque
    es el que decide la categoría de código de red."""
    _sembrar_edificio(red_sembrada, restringida=0, radio_grados=0.005)

    expediente = evaluar_punto(LAT, LON, tecnologia="FV", potencia_mw=50.0, radio_km=30)

    assert expediente["potencia_solicitada_mw"] == 50.0
    assert expediente["potencia_instalable_mw"] != 50.0
    assert expediente["dictamen"]["potencia_mw"] == 50.0


def test_sin_potencia_solicitada_no_se_inventa_un_dictamen(red_sembrada):
    """Mirar qué hay en un sitio no exige haber decidido aún qué construir."""
    _sembrar_edificio(red_sembrada, restringida=0, radio_grados=0.005)

    expediente = evaluar_punto(LAT, LON, tecnologia="FV", radio_km=30)

    assert expediente["potencia_solicitada_mw"] is None


# --- los avisos, que son la mitad del producto ---------------------------------------


def _frases(aviso: str) -> list[str]:
    return [f.strip() for f in aviso.split(". ") if f.strip()]


def test_el_aviso_no_repite_la_misma_frase_dos_veces(red_sembrada):
    """Un aviso que se repite literalmente resta credibilidad a todo lo demás, y quien lo
    lee es justo quien no puede permitirse dudar de estos textos. El duplicado era mío:
    `expediente_de` ya arrastra el aviso del contexto y yo lo anteponía otra vez."""
    expediente = evaluar_punto(LAT, LON, tecnologia="FV", radio_km=30)

    frases = _frases(expediente["cobertura"]["aviso"])
    assert len(frases) == len(set(frases)), f"frases repetidas en: {frases}"


def test_el_aviso_de_los_nudos_cuenta_lo_que_hay_hoy_en_la_base(red_sembrada):
    """El texto decía «el enlace solo cubre 162 de 950» a mano, y tras fundir los nudos ya
    no era cierto. Un dato viejo escrito con seguridad es peor que no decir nada: nadie
    sospecha de una cifra concreta. Ahora se cuenta de la base cada vez."""
    resultado = red_cerca_de(LAT, LON, radio_km=5, conn=red_sembrada)

    aviso = resultado["cobertura"]["aviso"]
    assert "162 de 950" not in aviso
    # Un nudo sembrado, enlazado por su subestación, y ninguno con coordenada propia.
    assert "1 de 1" in aviso


def test_unir_avisos_conserva_lo_que_cada_uno_aporta_de_su_cosecha():
    """Deduplicar por bloques habría tirado el segundo aviso entero por compartir la
    primera frase con el primero, y con él la parte que solo él dice."""
    unido = unir_avisos("No se ha mirado. Faltan capas", "No se ha mirado. Falta Catastro")

    assert unido == "No se ha mirado. Faltan capas. Falta Catastro."
