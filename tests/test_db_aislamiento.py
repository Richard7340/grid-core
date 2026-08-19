"""Los tests no pueden escribir en la base de trabajo sin decirlo.

El conftest lleva desde el principio un aviso: «se aprendió por las malas: la suite vaciaba
gridcore, donde vive el master real». La defensa que se puso entonces funciona, pero solo
para quien pide el fixture `conn` del conftest. Cuatro ficheros definen un fixture propio
llamado igual, y un fixture local **sombrea al global sin avisar**: esos tests llevaban
tiempo aplicando esquemas y volcando datos sobre la base viva, y desde fuera la suite se
veía protegida.

Hay una excepción legítima, y por eso este módulo no prohíbe sino que obliga a declarar:
los tests de AUDITORÍA (¿queda algún edificio sin cruzar? ¿hay cálculos desfasados?) tienen
que mirar la base real, porque contra una base vacía pasarían siempre en verde sin
comprobar nada. Eso sería peor que el problema que arreglan.

La regla, entonces: a la base viva se va a propósito y se nota, no por omisión.
"""

import os

import pytest

from grid_core.db import DSN_POR_DEFECTO, conectar, conectar_a_la_viva

pytestmark = pytest.mark.db


def test_conectar_respeta_la_base_que_fija_el_entorno():
    """Por omisión, un test va a la base de pruebas: nunca a la de trabajo."""
    with conectar() as c, c.cursor() as cur:
        cur.execute("SELECT current_database()")
        base = cur.fetchone()[0]

    assert base == "gridcore_test"


def test_sin_variable_de_entorno_se_conecta_a_la_de_trabajo():
    """Fuera de los tests no hay GRID_DSN, y el CLI tiene que seguir yendo a gridcore."""
    assert DSN_POR_DEFECTO.endswith("/gridcore")


def test_a_la_base_viva_se_va_con_una_funcion_distinta():
    """Auditar producción es legítimo, pero tiene que escribirse de otra manera."""
    with conectar_a_la_viva() as c, c.cursor() as cur:
        cur.execute("SELECT current_database()")
        base = cur.fetchone()[0]

    assert base == "gridcore"


def test_ningun_fixture_local_se_cuela_en_la_base_de_trabajo():
    """La comprobación que faltaba: que ningún fichero de test sombree la protección.

    Se mira el código fuente porque el fallo es de escritura, no de ejecución: un fixture
    mal puesto solo se manifiesta el día que borra algo.
    """
    from pathlib import Path

    culpables = []
    for fichero in Path(__file__).parent.glob("test_*.py"):
        if fichero.name == Path(__file__).name:
            continue  # este fichero nombra las bases a propósito: es de lo que trata
        texto = fichero.read_text(encoding="utf-8")
        if "def conn(" in texto and "conectar()" in texto:
            # Definir un fixture propio está bien; lo que no vale es que apunte a la viva
            # sin decirlo. `conectar()` ya respeta el entorno, así que esto solo salta si
            # alguien vuelve a fijar la base de trabajo a mano.
            if "gridcore\"" in texto or "gridcore'" in texto:
                culpables.append(fichero.name)

    assert not culpables, f"apuntan a la base de trabajo sin declararlo: {culpables}"


def test_la_variable_de_entorno_esta_puesta_durante_la_suite():
    """Si el conftest dejara de ponerla, todo lo anterior se caería sin hacer ruido."""
    assert os.environ.get("GRID_DSN", "").endswith("/gridcore_test")
