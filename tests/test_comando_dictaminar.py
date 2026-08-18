"""Los comandos que ponen el dictamen y la búsqueda al alcance de la mano.

Un motor que solo se puede llamar desde Python no lo usa nadie. Estos dos comandos son la
diferencia entre tener el conocimiento y poder consultarlo:

    grid dictamen --comunidad "La Rioja" --tecnologia FV --potencia 20 --tension 45
    grid buscar --tecnologia FV --potencia 20 --sin-alertas

Lo que se imprime tiene que poder defenderse: cada línea lleva su norma detrás.
"""

import pytest

from grid_core.comandos.dictaminar import formatear_dictamen, formatear_resumen_busqueda
from grid_core.analisis.dictamen import dictamen_de
from grid_core.motor.filtro import Candidato, filtrar
from grid_core.motor.parametros import Parametros


# ---------------------------------------------------------------------------
# El dictamen impreso
# ---------------------------------------------------------------------------

def test_el_dictamen_impreso_dice_la_categoria_de_red():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV", potencia_mw=20, tension_kv=132)

    salida = formatear_dictamen(d)

    assert "tipo D" in salida


def test_agrupa_los_avisos_por_gravedad():
    """Leer veinte avisos en fila no sirve: hay que saber cuáles son cuáles."""
    d = dictamen_de(comunidad="Cataluña", tecnologia="FV", potencia_mw=50, tension_kv=132)

    salida = formatear_dictamen(d)

    assert "COMPROBAR SOBRE EL TERRENO" in salida
    assert "CUESTA DINERO" in salida


def test_cada_aviso_impreso_lleva_su_norma():
    """Sin la norma, el aviso no se puede defender delante de nadie."""
    d = dictamen_de(comunidad="La Rioja", tecnologia="FV", potencia_mw=20, tension_kv=45)

    salida = formatear_dictamen(d)

    assert "Ley" in salida or "Decreto" in salida


def test_las_ventanas_aparecen_con_su_caducidad():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV", potencia_mw=4, tension_kv=20)

    salida = formatear_dictamen(d)

    assert "2028" in salida


def test_un_dictamen_sin_avisos_lo_dice_en_vez_de_quedarse_en_blanco():
    """Una salida vacía se lee como un error. Hay que decir que no hay nada."""
    class Vacio:
        comunidad, tecnologia, potencia_mw, tension_kv = "X", "FV", 1.0, 20.0
        categoria_red, avisos, coste_estimado_eur = "B", [], None
        bloqueantes_a_comprobar: list = []
        def por_gravedad(self, g): return []

    salida = formatear_dictamen(Vacio())

    assert "sin avisos" in salida.lower() or "nada" in salida.lower()


def test_se_avisa_de_que_no_hay_costes_calculados():
    """El hueco tiene que verse, o alguien creerá que el coste es cero."""
    d = dictamen_de(comunidad="Aragón", tecnologia="FV", potencia_mw=20, tension_kv=132)

    salida = formatear_dictamen(d)

    assert "no hay cifra" in salida.lower() or "sin cifra" in salida.lower()


# ---------------------------------------------------------------------------
# El resumen de la búsqueda
# ---------------------------------------------------------------------------

def _candidatos():
    def uno(id_, comunidad, mw):
        return Candidato(
            id=id_, nombre=f"Nudo {id_}", provincia="", ambito="rdt",
            capacidad_mw=mw, superficie_libre_ha=200.0, distancia_nudo_m=500.0,
            bloqueantes_comprobados=True, tension_kv=45.0, comunidad=comunidad,
        )
    return [uno("A", "La Rioja", 80.0), uno("B", "Aragón", 120.0)]


def test_el_resumen_separa_los_limpios_de_los_que_hay_que_comprobar():
    r = filtrar(_candidatos(), potencia_mw=20, parametros=Parametros.base("FV"))

    salida = formatear_resumen_busqueda(r)

    assert "limpios" in salida.lower()
    assert "comprobar" in salida.lower()


def test_el_resumen_dice_donde_espera_mas_trabajo():
    """Saber que Cataluña tiene 189 nudos con alertas cambia por dónde empiezas."""
    r = filtrar(_candidatos(), potencia_mw=20, parametros=Parametros.base("FV"))

    salida = formatear_resumen_busqueda(r)

    assert "La Rioja" in salida


def test_una_busqueda_sin_resultados_lo_dice_claramente():
    r = filtrar([], potencia_mw=20, parametros=Parametros.base("FV"))

    salida = formatear_resumen_busqueda(r)

    assert "ningún nudo" in salida.lower() or "sin resultados" in salida.lower()


# ---------------------------------------------------------------------------
# Dictaminar nudos sin fingir datos que no tenemos
# ---------------------------------------------------------------------------

def test_se_pueden_dictaminar_nudos_sin_datos_de_superficie():
    """La consulta de margen no trae superficie ni distancia.

    Meterlas a cero para poder llamar al filtro descartaba los 1.272 nudos: el filtro
    hacía su trabajo sobre un dato inventado. Aquí se dictamina lo que sí se sabe.
    """
    from grid_core.comandos.dictaminar import dictaminar_nudos

    nudos = [
        {"nombre": "A", "comunidad": "La Rioja", "tension_kv": 45.0, "margen_mw": 80.0},
        {"nombre": "B", "comunidad": "Aragón", "tension_kv": 45.0, "margen_mw": 120.0},
    ]

    resultado = dictaminar_nudos(nudos, tecnologia="FV", potencia_mw=20)

    assert len(resultado) == 2
    assert all(d is not None for _, d in resultado)


def test_el_listado_separa_limpios_de_los_que_hay_que_comprobar():
    from grid_core.comandos.dictaminar import dictaminar_nudos, formatear_nudos

    nudos = [
        {"nombre": "A", "comunidad": "La Rioja", "tension_kv": 45.0, "margen_mw": 80.0},
        {"nombre": "B", "comunidad": "Madrid", "tension_kv": 45.0, "margen_mw": 120.0},
    ]

    salida = formatear_nudos(dictaminar_nudos(nudos, tecnologia="FV", potencia_mw=20))

    assert "comprobar" in salida.lower()


def test_se_avisa_de_que_no_se_ha_mirado_el_suelo():
    """Sin superficie ni distancia no hay veredicto técnico, y hay que decirlo."""
    from grid_core.comandos.dictaminar import dictaminar_nudos, formatear_nudos

    nudos = [{"nombre": "A", "comunidad": "Aragón", "tension_kv": 45.0, "margen_mw": 80.0}]

    salida = formatear_nudos(dictaminar_nudos(nudos, tecnologia="FV", potencia_mw=20))

    assert "superficie" in salida.lower()
