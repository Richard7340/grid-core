"""Vuelca los códigos de red a la base, para poder cruzarlos con los nudos.

En el JSON sirven para calcular; en la base sirven para PREGUNTAR. Y la pregunta que
importa no se puede responder con un fichero: la categoría depende de la tensión del punto
de conexión, así que la misma potencia en dos nudos distintos cae en categorías distintas y
arrastra requisitos distintos. Con los 5.739 nudos ya cargados, eso es una consulta.

El volcado es idempotente: borra y reescribe. Se repite cada vez que cambia la norma, y en
este terreno cambia — el 12/05/2026 entra la Orden TED/82/2026 y el tipo A pasa a tener que
soportar huecos de tensión.
"""

import json
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[3] / "config" / "codigos_red.json"


def volcar_codigos_red(conn) -> dict[str, int]:
    """Deja la base con lo que dice el catálogo, ni más ni menos."""
    catalogo = json.loads(FICHERO.read_text(encoding="utf-8"))

    with conn.cursor() as cur:
        # Borrar y reescribir en vez de actualizar: así una norma que desaparece del
        # catálogo desaparece también de la base, en vez de quedarse viva sin que nadie
        # se dé cuenta.
        cur.execute("TRUNCATE codigos_red.umbral, codigos_red.requisito, codigos_red.escalon")

        umbrales = 0
        for ambito, tabla in catalogo["umbrales"].items():
            for franja in tabla["categorias"]:
                cur.execute(
                    """
                    INSERT INTO codigos_red.umbral
                        (ambito, categoria, pmax_min_mw, pmax_max_mw, tension_d_kv,
                         norma, articulo)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        ambito,
                        franja["categoria"],
                        franja["pmax_min_mw"],
                        franja["pmax_max_mw"],
                        tabla["tension_d_kv"],
                        tabla["norma"],
                        tabla["articulo"],
                    ),
                )
                umbrales += 1

        requisitos = 0
        for r in catalogo["requisitos"]:
            cur.execute(
                """
                INSERT INTO codigos_red.requisito
                    (nombre, categorias, que_exige, capex, norma, articulo, desde)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    r["nombre"],
                    r["categorias"],
                    r["que_exige"],
                    r.get("capex", False),
                    r["norma"],
                    r["articulo"],
                    r.get("desde"),
                ),
            )
            requisitos += 1

        escalones = 0
        for e in catalogo["escalones_de_coste"]:
            cur.execute(
                """
                INSERT INTO codigos_red.escalon
                    (nombre, umbral_mw, umbral_mw_no_peninsular, que_cambia,
                     por_que_importa, norma, articulo)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    e["nombre"],
                    e["umbral_mw"],
                    e.get("umbral_mw_no_peninsular"),
                    e["que_cambia"],
                    e["por_que_importa"],
                    e["norma"],
                    e["articulo"],
                ),
            )
            escalones += 1

    return {"umbrales": umbrales, "requisitos": requisitos, "escalones": escalones}
