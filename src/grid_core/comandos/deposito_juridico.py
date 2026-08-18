"""Vuelca a la base el autoconsumo, las comunidades energéticas y la expropiación.

Que estén en JSON sirve para calcular. Que estén en la base sirve para CRUZARLOS con la
geografía, que es lo que hace falta para pintar un mapa: el radio de proximidad se traza
desde un punto, la zona de reto demográfico se resuelve contra el padrón, y el umbral de
acuerdos previos depende de la comunidad donde caiga cada nudo. Nada de eso se puede hacer
leyendo un fichero.

El volcado borra y reescribe. Es a propósito: si una norma desaparece del catálogo tiene
que desaparecer de la base, en vez de quedarse viva sin que nadie se dé cuenta. Y en este
terreno desaparecen cosas, que para eso guardamos también lo derogado.
"""

import json
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[3] / "config"


def _leer(nombre: str) -> dict:
    return json.loads((CONFIG / nombre).read_text(encoding="utf-8"))


def volcar_juridico(conn) -> dict[str, int]:
    """Deja la base con lo que dicen los catálogos, ni más ni menos."""
    autoconsumo = _leer("autoconsumo.json")
    comunidades = _leer("comunidades_energeticas.json")
    expropiacion = _leer("expropiacion.json")
    cuentas = {}

    with conn.cursor() as cur:
        cur.execute(
            "TRUNCATE autoconsumo.criterio_proximidad, autoconsumo.regimen, "
            "autoconsumo.figura_comunitaria, autoconsumo.normativa_comunitaria, "
            "suelo.facultad_expropiar, suelo.umbral_acuerdo_previo"
        )

        for c in autoconsumo["criterios_de_proximidad"]:
            cur.execute(
                """
                INSERT INTO autoconsumo.criterio_proximidad
                    (clave, titulo, distancia_max_m, potencia_max_mw, tecnologias, tipo,
                     norma, articulo, vigente_desde, nota)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (c["clave"], c["titulo"], c["distancia_max_m"], c["potencia_max_mw"],
                 c["tecnologias"], c["tipo"], c["norma"], c["articulo"],
                 c["vigente_desde"], c["nota"]),
            )
        cuentas["criterios_proximidad"] = len(autoconsumo["criterios_de_proximidad"])

        for r in autoconsumo["regimenes_por_potencia"]:
            cur.execute(
                """
                INSERT INTO autoconsumo.regimen
                    (clave, potencia_max_kw, compensacion_simplificada,
                     garantia_40_eur_kw, autorizacion_administrativa,
                     inscripcion_raipree, norma, nota)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (r["clave"], r["potencia_max_kw"], r["compensacion_simplificada"],
                 r["garantia_40_eur_kw"], r["autorizacion_administrativa"],
                 r["inscripcion_raipree"], r["norma"], r["nota"]),
            )
        cuentas["regimenes"] = len(autoconsumo["regimenes_por_potencia"])

        for f in comunidades["figuras"]:
            cur.execute(
                """
                INSERT INTO autoconsumo.figura_comunitaria
                    (clave, nombre, operativa, exige_proximidad, proximidad_km,
                     solo_renovables, quien_puede_ser_socio, norma, nota)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (f["clave"], f["nombre"], f["operativa"], f["exige_proximidad"],
                 f["proximidad_km"], f["solo_renovables"], f["quien_puede_ser_socio"],
                 f["norma"], f["nota"]),
            )
        cuentas["figuras"] = len(comunidades["figuras"])

        for n in comunidades["normativa_autonomica"]:
            cur.execute(
                """
                INSERT INTO autoconsumo.normativa_comunitaria
                    (comunidad, norma, regimen_completo, suelo_publico,
                     poligono_industrial, que_aporta, aviso)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (n["comunidad"], n["norma"], n["aporta_regimen_completo"],
                 n["suelo_publico"], n["poligono_industrial"], n["que_aporta"],
                 n.get("aviso")),
            )
        cuentas["normativa_comunitaria"] = len(comunidades["normativa_autonomica"])

        for q in expropiacion["quien_puede_expropiar"]:
            cur.execute(
                """
                INSERT INTO suelo.facultad_expropiar
                    (tecnologia, puede, norma, articulo, nota)
                VALUES (%s, %s, %s, %s, %s)
                """,
                # `puede` puede ser None a propósito: NULL y false dicen cosas distintas.
                # Uno es «no», el otro es «la ley no lo resuelve».
                (q["tecnologia"], q["puede"], q["norma"], q["articulo"], q["nota"]),
            )
        cuentas["facultades"] = len(expropiacion["quien_puede_expropiar"])

        for u in expropiacion["umbrales_de_acuerdo_previo"]:
            cur.execute(
                """
                INSERT INTO suelo.umbral_acuerdo_previo
                    (comunidad, pct_superficie, pct_fincas, tecnologias, norma,
                     articulo, nota)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (u["comunidad"], u["pct_superficie"], u["pct_fincas"], u["tecnologias"],
                 u["norma"], u["articulo"], u["nota"]),
            )
        cuentas["umbrales"] = len(expropiacion["umbrales_de_acuerdo_previo"])

    return cuentas
