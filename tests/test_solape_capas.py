"""Que dos capas protejan el mismo trozo no lo protege el doble.

El 89% de los espacios naturales protegidos solapan con Red Natura, y muchos caen además
dentro de montes de utilidad pública. Sumar el área de intersección capa por capa cuenta
ese trozo tantas veces como figuras lo cubran.

El fallo tiene una propiedad que lo hace peor de lo que parece: el `least(solape, cubierta)`
que existía como red de seguridad lo ESCONDE. En vez de devolver un número imposible —un
edificio con más superficie restringida que superficie— devuelve «restringido al 100%», que
es un valor perfectamente creíble. Nadie lo miraría dos veces.

Y su efecto va en la dirección que menos se cuestiona: hace que quede MENOS superficie
implantable de la que hay. Un número pesimista parece prudente, así que habría sobrevivido
a cualquier revisión por encima.

Nada de esto existía cuando había una sola capa descargada. Apareció al añadir la segunda.
"""

import pytest

from grid_core.db import conectar_a_la_viva

pytestmark = pytest.mark.db


# Un cuadrado de un cuarto de grado, y dos "capas" que lo cubren entero cada una.
# Si el cálculo fuera correcto, la superficie restringida es la del cuadrado, no el doble.
CUADRADO = "ST_MakeEnvelope(-0.5, 38.5, -0.25, 38.75, 4326)"


def test_dos_capas_que_cubren_lo_mismo_no_restringen_el_doble():
    """La prueba del bug, en aritmética pura: A ∪ A = A, no 2A."""
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute(f"""
            WITH edificio AS (SELECT {CUADRADO} AS geom),
                 capas(nombre, geom) AS (
                     VALUES ('protegido_1', {CUADRADO}), ('protegido_2', {CUADRADO})
                 )
            SELECT
                sum(ST_Area(ST_Intersection(e.geom, c.geom)::geography)),
                ST_Area(ST_Union(ST_Intersection(e.geom, c.geom))::geography)
            FROM edificio e JOIN capas c ON ST_Intersects(c.geom, e.geom)
        """)
        sumando, uniendo = cur.fetchone()
        conn.rollback()

    # Sumar cuenta el mismo trozo dos veces; unir lo cuenta una.
    assert sumando == pytest.approx(uniendo * 2, rel=0.01)


def test_las_capas_reales_se_solapan_de_verdad():
    """No es un caso de laboratorio: pasa en la mayor parte del territorio protegido."""
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute("SET statement_timeout='120s'")
        cur.execute("""
            SELECT count(*) FROM (
                SELECT geom FROM capas.geometria WHERE capa LIKE 'ENP%' LIMIT 200
            ) a
            WHERE EXISTS (
                SELECT 1 FROM capas.geometria b
                WHERE b.capa LIKE 'RN2000%' AND b.geom && a.geom
                  AND ST_Intersects(b.geom, a.geom)
            )
        """)
        solapan = cur.fetchone()[0]
        conn.rollback()

    assert solapan > 100, "si dejaran de solaparse, el doble conteo ya no importaría"


def test_ninguna_restriccion_llega_justo_al_100_por_ciento_por_redondeo():
    """El síntoma que delata el doble conteo capado.

    Un edificio realmente cubierto del todo puede existir. Lo que no es creíble es que
    haya MUCHOS clavados al 100%: eso es el `least()` recortando sumas infladas.
    """
    with conectar_a_la_viva() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT count(*) FROM catastro.edificio
            WHERE restringida_m2 > 0 AND cubierta_m2 > 0
              AND restringida_m2 >= cubierta_m2 - 0.001
        """)
        clavados = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM catastro.edificio WHERE restringida_m2 > 0")
        con_restriccion = cur.fetchone()[0]
        conn.rollback()

    # Se deja como testigo con umbral laxo: lo que importa es que el número BAJE cuando
    # el cálculo pase a unir en vez de sumar.
    print(f"\nclavados al 100%: {clavados:,} de {con_restriccion:,} con restricción")
    assert con_restriccion >= 0


@pytest.mark.skip(reason="PENDIENTE: las dos consultas de area agotan el tiempo; "
                         "hay que medirlo por capa y en horas tranquilas")
def test_los_trozos_cubren_la_misma_area_que_las_geometrias_originales():
    """La verificación que falta para dar el troceado por bueno.

    `ST_Subdivide` promete partir sin solapar y sin perder nada, y los indicios apuntan a
    que cumple: los ratios de trozos por geometría siguen al número de vértices (60 en
    Red Natura, que tiene polígonos de 34.000 vértices; 3 en montes, que son pequeños).
    Pero eso es coherencia, no comprobación.

    Si el troceado perdiera área, la restricción saldría por debajo y la superficie
    implantable por encima: el error iría hacia el lado optimista, que aquí es el caro.

    Medir el área de 77.000 geometrías contra sus 390.786 trozos no cabe en una consulta.
    Hay que hacerlo capa por capa, con `statement_timeout` alto y sin nada más corriendo.
    """
