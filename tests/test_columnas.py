from grid_core.ingesta.columnas import indexar, normalizar


def test_quita_las_notas_al_pie():
    assert normalizar("Coordenada UTM X [1]") == "coordenada_utm_x"


def test_iguala_mayusculas_y_tildes():
    assert normalizar("Nivel de Tensión (kV)") == normalizar("Nivel de tensión (kV)")


def test_iguala_capacidad_ocupada_de_las_dos_distribuidoras():
    assert normalizar("Capacidad Ocupada (MW) [3]") == normalizar("Capacidad ocupada (MW)")


def test_ignora_espacios_sobrantes_y_bom():
    assert normalizar("﻿Gestor de red") == "gestor_de_red"
    assert normalizar("Nudo limitado por Scc ") == "nudo_limitado_por_scc"


def test_los_duplicados_reciben_sufijo():
    # e-distribución repite Provincia y Municipio: la primera es el código, la última el nombre
    indice = indexar(["Gestor de red", "Provincia", "Municipio", "Provincia", "Municipio"])

    assert indice == {
        "gestor_de_red": 0,
        "provincia": 1,
        "municipio": 2,
        "provincia_2": 3,
        "municipio_2": 4,
    }
