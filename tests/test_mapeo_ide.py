"""Mapeo del CSV de i-DE, con dos filas reales de su fichero de agosto de 2026.

Su columna "Subestación" no es un nombre sino un código numérico, y el nombre real vive
en "Denominación del Punto de Conexión". Comparar nombres contra códigos era lo que
hacía que la reconciliación de i-DE casara 2 filas de 2.989.
"""

from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio

# ALI T3 y ALI T4: misma subestación (3017), misma tensión (13,2 kV), misma capacidad
# disponible porque comparten bolsa, y ocupación distinta.
FILAS = [
    {
        "gestor_de_red": "R1-001", "provincia": "Araba/Álava", "municipio": "Vitoria-Gasteiz",
        "coordenada_utm_x": "523922,106338171", "coordenada_utm_y": "4744874,00934341",
        "subestacion": "3017", "nivel_de_tension_kv": "13,2",
        "capacidad_disponible_mw": "6,21",
        "capacidad_comprometida_por_cuestiones_regulatorias": "0",
        "capacidad_ocupada_mw": "0,3", "capacidad_admitida_y_no_resuelta_mw": "0",
        "posiciones_ocupadas": "", "posiciones_libres": "",
        "nudo_afeccion_rdt": "ALI 220", "nudo_limitado_por_scc": "0", "nudo_0": "0",
        "comentarios": "",
        "denominacion_del_punto_de_conexion": "ALI T3",
        "identificador_del_punto_de_conexion": "0101065005",
    },
    {
        "gestor_de_red": "R1-001", "provincia": "Araba/Álava", "municipio": "Vitoria-Gasteiz",
        "coordenada_utm_x": "523922,106338171", "coordenada_utm_y": "4744874,00934341",
        "subestacion": "3017", "nivel_de_tension_kv": "13,2",
        "capacidad_disponible_mw": "6,21",
        "capacidad_comprometida_por_cuestiones_regulatorias": "0",
        "capacidad_ocupada_mw": "0", "capacidad_admitida_y_no_resuelta_mw": "0",
        "posiciones_ocupadas": "", "posiciones_libres": "",
        "nudo_afeccion_rdt": "ALI 220", "nudo_limitado_por_scc": "0", "nudo_0": "0",
        "comentarios": "",
        "denominacion_del_punto_de_conexion": "ALI T4",
        "identificador_del_punto_de_conexion": "0101065007",
    },
]


def _lote():
    return filas_a_dominio(FILAS, MAPEOS[("R1-001", "gen")], "2026-08", "gen")


def test_las_dos_posiciones_son_la_misma_subestacion():
    lote = _lote()

    assert len({s.id for s in lote.subestaciones}) == 1


def test_cada_posicion_lleva_su_identificador_oficial():
    lote = _lote()

    assert [c.posicion for c in lote.capacidades] == ["0101065005", "0101065007"]


def test_la_posicion_conserva_su_nombre_legible():
    lote = _lote()

    assert [c.posicion_nombre for c in lote.capacidades] == ["ALI T3", "ALI T4"]


def test_comparten_disponible_pero_no_ocupada():
    """Lo que se perdía cuando una fila pisaba a la otra."""
    lote = _lote()

    assert [c.disponible_mw for c in lote.capacidades] == [6.21, 6.21]
    assert [c.ocupada_mw for c in lote.capacidades] == [0.3, 0.0]


def test_el_nombre_de_la_subestacion_sale_de_la_denominacion_no_del_codigo():
    lote = _lote()

    assert lote.subestaciones[0].nombre == "ALI T3"
    assert lote.subestaciones[0].codigo == "3017"


def test_se_queda_con_el_nudo_de_transporte_que_declara_ide():
    """178 nudos declarados por la propia distribuidora: el enlace con la red de REE
    sin tener que deducirlo por cercanía."""
    lote = _lote()

    assert lote.subestaciones[0].nudo_rdt_declarado == "ALI 220"


def test_las_coordenadas_de_ide_se_resuelven_en_el_huso_30():
    """Publica todo en huso 30, también en las provincias cuyo huso natural es otro.
    Comprobado sobre las 2.989 filas de agosto: las 2.989 resuelven en el 30."""
    lote = _lote()
    sub = lote.subestaciones[0]

    assert sub.huso_utm == 30
    assert 42.5 < sub.lat < 43.2
    assert -3.0 < sub.lon < -2.4  # Vitoria-Gasteiz está en lon -2.67
