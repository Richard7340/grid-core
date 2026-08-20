"""Llevar la geolocalización de los nudos de una instalación a la otra, sin degradar nada.

La torre tiene los 950 nudos de transporte y ninguno situado; el Mac los tiene con punto,
tensión y procedencia de la coordenada. Lo que viaja es ESO, y solo eso: la capacidad de
esos nudos manda en la torre, y las subestaciones no se tocan aquí porque la torre tiene
1.566 más que el Mac y vienen de un master más nuevo.

La regla que gobierna el módulo entero es que el destino nunca pierde: se rellenan huecos
y se mejora lo que se pueda demostrar que es mejor, y en la duda no se toca. Un NULL del
origen no es información, así que jamás pisa un dato del destino.
"""

import pytest

from grid_core.consolidacion.fusion_nudos import (
    aplicar_fusion_de_enlaces,
    aplicar_fusion_de_nudos,
    fundir_enlaces_subestacion,
    fundir_nudos,
    planear_fusion_de_enlaces,
    planear_fusion_de_nudos,
)
from grid_core.dominio import CapacidadRdt, NudoRdt, Subestacion
from grid_core.ingesta.registro import anotar_carga
from grid_core.repositorio import (
    guardar_capacidad_rdt,
    guardar_nudos,
    guardar_subestaciones,
)

pytestmark = pytest.mark.db


def _nudo(id="N1", nombre="Nudo uno", lat=None, lon=None, coord_origen=None,
          coord_muestras=None, tension_kv=None):
    return NudoRdt(id=id, nombre=nombre, lat=lat, lon=lon, coord_origen=coord_origen,
                   coord_muestras=coord_muestras, tension_kv=tension_kv)


def _situado(id="N1", lat=40.0, lon=-3.0, origen="subestacion", muestras=1, tension=None):
    return _nudo(id=id, lat=lat, lon=lon, coord_origen=origen, coord_muestras=muestras,
                 tension_kv=tension)


def _carga(conn, fichero="master-v22.xlsx", sha="aaa"):
    return anotar_carga(conn, fuente="master", periodo="2026-01", servicio="entidades",
                        fichero=fichero, sha256=sha, filas=1, estado="ok")


def _geolocalizacion(conn, nudo_id="N1"):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT ST_X(geom), ST_Y(geom), coord_origen, coord_muestras, tension_kv "
            "FROM red.nudo_rdt WHERE id = %s",
            (nudo_id,),
        )
        return cur.fetchone()


def test_el_plan_senala_el_nudo_que_el_destino_tiene_sin_situar(origen, destino):
    """El caso que motiva el módulo: 950 nudos que existen en las dos y solo una sabe dónde."""
    guardar_nudos(origen, [_situado()])
    guardar_nudos(destino, [_nudo()])

    plan = planear_fusion_de_nudos(origen, destino)

    assert [c.nudo_id for c in plan.cambios] == ["N1"]
    assert "geom" in plan.cambios[0].columnas


def test_planear_no_escribe_nada_en_el_destino(origen, destino):
    """Igual que en la capacidad: se puede leer entero lo que va a pasar antes de que pase."""
    guardar_nudos(origen, [_situado()])
    guardar_nudos(destino, [_nudo()])

    planear_fusion_de_nudos(origen, destino)

    assert _geolocalizacion(destino) == (None, None, None, None, None)


def test_aplicar_situa_el_nudo_con_su_procedencia_a_cuestas(origen, destino):
    """El punto sin de dónde sale es peor que no tenerlo: parece contrastable y no lo es."""
    guardar_nudos(origen, [_situado(lat=40.4, lon=-3.7, origen="osm", muestras=1)])
    guardar_nudos(destino, [_nudo()])
    plan = planear_fusion_de_nudos(origen, destino)

    aplicar_fusion_de_nudos(destino, plan)

    lon, lat, coord_origen, muestras, _ = _geolocalizacion(destino)
    assert (round(lon, 4), round(lat, 4)) == (-3.7, 40.4)
    assert (coord_origen, muestras) == ("osm", 1)


def test_un_nudo_ya_situado_en_el_destino_no_se_toca(origen, destino):
    """La torre manda sobre lo suyo. Traer un punto distinto encima sería decidir por ella
    cuál de los dos es bueno, y eso no lo puede saber esta función."""
    guardar_nudos(origen, [_situado(lat=41.0, lon=-4.0, origen="osm", muestras=1)])
    guardar_nudos(destino, [_situado(lat=40.0, lon=-3.0, origen="subestacion", muestras=1)])
    plan = planear_fusion_de_nudos(origen, destino)

    aplicar_fusion_de_nudos(destino, plan)

    lon, lat, coord_origen, _, _ = _geolocalizacion(destino)
    assert (round(lon, 4), round(lat, 4)) == (-3.0, 40.0)
    assert coord_origen == "subestacion"


def test_un_hueco_en_el_origen_jamas_pisa_un_dato_del_destino(origen, destino):
    """El caso que de verdad puede morder: el origen dice traer una coordenada MEJOR (una
    sola muestra frente a un centroide de 88) pero no trae punto. Una regla de mejora
    escrita mirando solo el contador copiaría ese NULL encima de un nudo bien situado y
    borraría en silencio el trabajo de geolocalizar. Sin punto no hay mejora que valga."""
    guardar_nudos(origen, [_nudo(coord_origen="subestacion", coord_muestras=1)])
    guardar_nudos(destino, [_situado(lat=40.0, lon=-3.0, origen="centroide", muestras=88)])

    plan = planear_fusion_de_nudos(origen, destino)

    assert plan.cambios == []


def test_una_coordenada_de_una_sola_muestra_mejora_un_centroide_de_ochenta_y_ocho(
    origen, destino
):
    """Las coordenadas de los nudos de REE son TODAS reconstruidas. Una que sale de una
    subestación concreta es un sitio real; el centro de masas de 88 no está en ningún sitio
    y no sirve para dibujar un anillo de prospección. Menos muestras es mejor, y es el
    único criterio con el que esta función se atreve a sustituir un dato del destino."""
    guardar_nudos(origen, [_situado(lat=41.0, lon=-4.0, origen="subestacion", muestras=1)])
    guardar_nudos(destino, [_situado(lat=40.0, lon=-3.0, origen="centroide", muestras=88)])
    plan = planear_fusion_de_nudos(origen, destino)

    aplicar_fusion_de_nudos(destino, plan)

    lon, lat, coord_origen, muestras, _ = _geolocalizacion(destino)
    assert (round(lon, 4), round(lat, 4)) == (-4.0, 41.0)
    assert (coord_origen, muestras) == ("subestacion", 1)


def test_un_centroide_del_origen_no_sustituye_a_un_punto_fino_del_destino(origen, destino):
    """La misma regla al revés. Es la mitad que se olvida y la que degrada el dato."""
    guardar_nudos(origen, [_situado(lat=41.0, lon=-4.0, origen="centroide", muestras=88)])
    guardar_nudos(destino, [_situado(lat=40.0, lon=-3.0, origen="subestacion", muestras=1)])

    plan = planear_fusion_de_nudos(origen, destino)

    assert plan.cambios == []


def test_si_no_consta_de_cuantas_muestras_sale_el_punto_del_destino_no_se_toca(
    origen, destino
):
    """No saber si el dato del destino es mejor NO es lo mismo que saber que es peor.
    En la duda se deja como está y se sigue: sustituir a ciegas es exactamente el modo de
    fallo silencioso que este repositorio lleva toda la semana pagando."""
    guardar_nudos(origen, [_situado(lat=41.0, lon=-4.0, origen="subestacion", muestras=1)])
    guardar_nudos(destino, [_situado(lat=40.0, lon=-3.0, origen="desconocido", muestras=None)])

    plan = planear_fusion_de_nudos(origen, destino)

    assert plan.cambios == []


def test_la_tension_que_le_falta_al_destino_tambien_viaja(origen, destino):
    """La tensión del nudo va en su NOMBRE y se recuperó leyéndolo: 13 nudos con tensión
    pasaron a 950. Sin ella no se puede decir en qué categoría de código de red cae un
    proyecto, así que es dato de decisión, no adorno."""
    guardar_nudos(origen, [_situado(tension=400.0)])
    guardar_nudos(destino, [_nudo()])
    plan = planear_fusion_de_nudos(origen, destino)

    aplicar_fusion_de_nudos(destino, plan)

    assert _geolocalizacion(destino)[4] == 400


def test_la_tension_del_destino_no_se_pisa_con_la_del_origen(origen, destino):
    """Misma regla que con el punto: se rellenan huecos, no se corrigen datos ajenos."""
    guardar_nudos(origen, [_situado(tension=400.0)])
    guardar_nudos(destino, [_nudo(tension_kv=220.0)])
    plan = planear_fusion_de_nudos(origen, destino)

    aplicar_fusion_de_nudos(destino, plan)

    assert _geolocalizacion(destino)[4] == 220


def test_el_nudo_que_se_situa_sabe_de_que_fichero_salio_la_coordenada(origen, destino):
    """El `carga_id` del origen no vale en el destino, así que se replica la carga entera y
    la fila apunta a la suya. Sin esto la coordenada llegaría sin poder contrastarse contra
    el fichero del que se reconstruyó."""
    guardar_nudos(origen, [_situado()], carga_id=_carga(origen, fichero="master-mac.xlsx",
                                                       sha="bbb"))
    guardar_nudos(destino, [_nudo()])
    plan = planear_fusion_de_nudos(origen, destino)

    aplicar_fusion_de_nudos(destino, plan)

    with destino.cursor() as cur:
        cur.execute(
            "SELECT c.fichero, c.sha256 FROM red.nudo_rdt n "
            "JOIN red.carga c ON c.id = n.carga_id WHERE n.id = 'N1'"
        )
        assert cur.fetchall() == [("master-mac.xlsx", "bbb")]


def test_un_nudo_que_solo_esta_en_el_origen_se_dice_y_no_se_inserta(origen, destino):
    """Esta función mejora nudos, no los crea. Insertar uno nuevo abriría sitio a capacidad
    y subestaciones que aquí no se han mirado, así que se deja nombrado y se decide aparte."""
    guardar_nudos(origen, [_situado(id="N-SOLO-ORIGEN")])

    plan = planear_fusion_de_nudos(origen, destino)
    aplicar_fusion_de_nudos(destino, plan)

    assert plan.solo_en_origen == ["N-SOLO-ORIGEN"]
    with destino.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.nudo_rdt")
        assert cur.fetchone()[0] == 0


def test_ni_la_capacidad_ni_las_subestaciones_del_destino_se_mueven(origen, destino):
    """El encargo es explícito: la torre manda en capacidad, y tiene 1.566 subestaciones más
    que el Mac de un master más nuevo. Traer aquí cualquiera de las dos las degradaría."""
    guardar_nudos(origen, [_situado()])
    guardar_nudos(destino, [_nudo()])
    guardar_capacidad_rdt(destino, [CapacidadRdt(nudo_id="N1", periodo="2026-01",
                                                 servicio="generacion", margen_mges_mw=50.0)])
    guardar_subestaciones(destino, [Subestacion(id="SUB-1", distribuidora="i-DE",
                                                nombre="Subestación uno", tension_kv=132.0)])
    guardar_capacidad_rdt(origen, [CapacidadRdt(nudo_id="N1", periodo="2026-01",
                                                servicio="generacion", margen_mges_mw=99.0)])
    guardar_subestaciones(origen, [Subestacion(id="SUB-1", distribuidora="i-DE",
                                               nombre="Otra cosa", tension_kv=20.0)])

    aplicar_fusion_de_nudos(destino, planear_fusion_de_nudos(origen, destino))

    with destino.cursor() as cur:
        cur.execute("SELECT margen_mges_mw FROM red.capacidad_rdt WHERE nudo_id = 'N1'")
        assert cur.fetchone()[0] == 50
        cur.execute("SELECT nombre, tension_kv FROM red.subestacion WHERE id = 'SUB-1'")
        assert cur.fetchone() == ("Subestación uno", 132)


def test_un_plan_viejo_no_pisa_lo_que_el_destino_haya_conseguido_entretanto(origen, destino):
    """Entre planear y aplicar puede pasar cualquier cosa, y un plan guardado de ayer no
    puede convertirse en una orden de sobrescribir. Cada cambio solo entra si el destino
    sigue exactamente como estaba cuando se miró."""
    guardar_nudos(origen, [_situado(lat=41.0, lon=-4.0)])
    guardar_nudos(destino, [_nudo()])
    plan = planear_fusion_de_nudos(origen, destino)

    # El destino se sitúa por su cuenta despues de haberse hecho el plan.
    guardar_nudos(destino, [_situado(lat=40.0, lon=-3.0, origen="propia", muestras=1)])
    resultado = aplicar_fusion_de_nudos(destino, plan)

    assert resultado.nudos == 0
    lon, lat, coord_origen, _, _ = _geolocalizacion(destino)
    assert (round(lon, 4), round(lat, 4), coord_origen) == (-3.0, 40.0, "propia")


def test_fundir_nudos_no_escribe_si_no_se_confirma(origen, destino):
    """El atajo de una sola llamada existe, pero en seco: devuelve el plan y no toca nada
    mientras nadie diga que lo ha mirado. La confirmación es la que escribe."""
    guardar_nudos(origen, [_situado()])
    guardar_nudos(destino, [_nudo()])

    plan, resultado = fundir_nudos(origen, destino)

    assert len(plan.cambios) == 1
    assert resultado is None
    assert _geolocalizacion(destino)[0] is None

    plan, resultado = fundir_nudos(origen, destino, confirmado=True)

    assert resultado.nudos == 1
    assert _geolocalizacion(destino)[0] is not None


# --- El enlace subestación→nudo -----------------------------------------------------
# Es topología, no geolocalización: qué nudo de transporte alimenta cada subestación. La
# torre tiene 7.605 subestaciones bien situadas (mejor que el Mac) pero solo 634 enlazadas,
# frente a 4.894 del Mac. Lo que viaja es LA COLUMNA DEL ENLACE Y NADA MÁS: traerse de paso
# la geolocalización de las subestaciones degradaría justo lo que la torre hace mejor.


def _subestacion(id="SUB-1", nudo=None, nombre="Subestación uno", lat=None, lon=None):
    return Subestacion(id=id, distribuidora="i-DE", nombre=nombre, tension_kv=132.0,
                       nudo_rdt_id=nudo, lat=lat, lon=lon)


def _enlace(conn, sub_id="SUB-1"):
    with conn.cursor() as cur:
        cur.execute("SELECT nudo_rdt_id FROM red.subestacion WHERE id = %s", (sub_id,))
        return cur.fetchone()[0]


def test_el_plan_senala_la_subestacion_que_el_destino_tiene_sin_enlazar(origen, destino):
    """El caso que motiva la ampliación: 4.894 enlaces en el Mac contra 634 en la torre."""
    guardar_nudos(origen, [_nudo()])
    guardar_nudos(destino, [_nudo()])
    guardar_subestaciones(origen, [_subestacion(nudo="N1")])
    guardar_subestaciones(destino, [_subestacion(nudo=None)])

    plan = planear_fusion_de_enlaces(origen, destino)

    assert plan.enlaces == [{"subestacion_id": "SUB-1", "nudo_rdt_id": "N1"}]
    assert _enlace(destino) is None


def test_aplicar_enlaza_sin_tocar_nada_mas_de_la_subestacion(origen, destino):
    """La torre tiene 7.605 subestaciones situadas, mejor que el Mac. Si esta función mueve
    un solo campo más que el enlace, degrada el dato que la torre hace mejor que nadie."""
    guardar_nudos(origen, [_nudo()])
    guardar_nudos(destino, [_nudo()])
    guardar_subestaciones(origen, [_subestacion(nudo="N1", nombre="Nombre viejo",
                                                lat=41.0, lon=-4.0)])
    guardar_subestaciones(destino, [_subestacion(nudo=None, nombre="Nombre bueno",
                                                 lat=40.0, lon=-3.0)])
    plan = planear_fusion_de_enlaces(origen, destino)

    aplicar_fusion_de_enlaces(destino, plan)

    with destino.cursor() as cur:
        cur.execute("SELECT nudo_rdt_id, nombre, ST_X(geom), ST_Y(geom) "
                    "FROM red.subestacion WHERE id = 'SUB-1'")
        nudo, nombre, lon, lat = cur.fetchone()
    assert nudo == "N1"
    assert nombre == "Nombre bueno"
    assert (round(lon, 4), round(lat, 4)) == (-3.0, 40.0)


def test_un_enlace_distinto_en_el_destino_es_conflicto_y_no_se_pisa(origen, destino):
    """Que las dos copias cuelguen la misma subestación de nudos distintos es una noticia,
    no un detalle que se resuelva al vuelo. Una de las dos está mal y hay que mirarlo."""
    guardar_nudos(origen, [_nudo(id="N1"), _nudo(id="N2")])
    guardar_nudos(destino, [_nudo(id="N1"), _nudo(id="N2")])
    guardar_subestaciones(origen, [_subestacion(nudo="N2")])
    guardar_subestaciones(destino, [_subestacion(nudo="N1")])

    plan = planear_fusion_de_enlaces(origen, destino)
    aplicar_fusion_de_enlaces(destino, plan)

    assert plan.enlaces == []
    assert [(c.subestacion_id, c.nudo_origen, c.nudo_destino) for c in plan.conflictos] == [
        ("SUB-1", "N2", "N1")
    ]
    assert _enlace(destino) == "N1"


def test_un_enlace_a_un_nudo_que_el_destino_no_conoce_se_aparta_y_se_dice(origen, destino):
    """La clave ajena lo rechazaría en el último momento y se llevaría por delante el lote
    entero. Y tragárselo sería peor: el enlace se perdería sin que nadie lo supiera."""
    guardar_nudos(origen, [_nudo(id="N-SOLO-ORIGEN")])
    guardar_subestaciones(origen, [_subestacion(nudo="N-SOLO-ORIGEN")])
    guardar_subestaciones(destino, [_subestacion(nudo=None)])

    plan = planear_fusion_de_enlaces(origen, destino)

    assert plan.enlaces == []
    assert plan.sin_nudo_en_destino == [
        {"subestacion_id": "SUB-1", "nudo_rdt_id": "N-SOLO-ORIGEN"}
    ]


def test_una_subestacion_sin_enlace_en_el_origen_no_borra_el_del_destino(origen, destino):
    """Un NULL no es información, tampoco aquí."""
    guardar_nudos(origen, [_nudo()])
    guardar_nudos(destino, [_nudo()])
    guardar_subestaciones(origen, [_subestacion(nudo=None)])
    guardar_subestaciones(destino, [_subestacion(nudo="N1")])

    plan = planear_fusion_de_enlaces(origen, destino)

    assert plan.enlaces == []
    assert plan.conflictos == []


def test_una_subestacion_que_solo_esta_en_el_origen_se_dice_y_no_se_inserta(origen, destino):
    """La torre tiene 1.566 subestaciones más y de un master más nuevo. Esta función enlaza
    las que ya existen; crear una traería un registro viejo a una base que sabe más."""
    guardar_nudos(origen, [_nudo()])
    guardar_subestaciones(origen, [_subestacion(id="SUB-SOLO-ORIGEN", nudo="N1")])

    plan = planear_fusion_de_enlaces(origen, destino)
    aplicar_fusion_de_enlaces(destino, plan)

    assert plan.solo_en_origen == ["SUB-SOLO-ORIGEN"]
    with destino.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion")
        assert cur.fetchone()[0] == 0


def test_un_plan_de_enlaces_viejo_no_pisa_lo_que_el_destino_haya_enlazado_entretanto(
    origen, destino
):
    """Misma garantía que en los nudos: el cambio solo entra si el hueco sigue vacío."""
    guardar_nudos(origen, [_nudo(id="N1"), _nudo(id="N2")])
    guardar_nudos(destino, [_nudo(id="N1"), _nudo(id="N2")])
    guardar_subestaciones(origen, [_subestacion(nudo="N2")])
    guardar_subestaciones(destino, [_subestacion(nudo=None)])
    plan = planear_fusion_de_enlaces(origen, destino)

    # El destino se entera por su cuenta, despues de haberse hecho el plan.
    guardar_subestaciones(destino, [_subestacion(nudo="N1")])
    resultado = aplicar_fusion_de_enlaces(destino, plan)

    assert resultado.enlaces == 0
    assert _enlace(destino) == "N1"


def test_fundir_enlaces_no_escribe_si_no_se_confirma(origen, destino):
    guardar_nudos(origen, [_nudo()])
    guardar_nudos(destino, [_nudo()])
    guardar_subestaciones(origen, [_subestacion(nudo="N1")])
    guardar_subestaciones(destino, [_subestacion(nudo=None)])

    plan, resultado = fundir_enlaces_subestacion(origen, destino)

    assert len(plan.enlaces) == 1
    assert resultado is None
    assert _enlace(destino) is None

    plan, resultado = fundir_enlaces_subestacion(origen, destino, confirmado=True)

    assert resultado.enlaces == 1
    assert _enlace(destino) == "N1"
