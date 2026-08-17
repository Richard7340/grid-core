"""Vuelca las fichas de normativa a la base, para que la plataforma pueda servirlas.

Las fichas JSON son la fuente que se revisa en git; la base es desde donde se consulta.
El volcado rehace la comunidad entera cada vez: una norma corregida o retirada tiene que
desaparecer, y un UPSERT dejaría viva la versión antigua conviviendo con la nueva.

Se guarda también lo que NO vale (derogado, anulado) porque callarlo no lo borra del
mundo: sigue circulando por informes y por webs desactualizadas, y un promotor que lo cite
no sabrá que lleva años fuera del ordenamiento.
"""

from grid_core.tramitacion.carga import fichas, leer_ficha


def _borrar_comunidad(conn, comunidad: str) -> None:
    """Deja la comunidad limpia antes de rehacerla. El orden respeta las claves ajenas."""
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM tramitacion.entregable WHERE hito_id IN "
            "(SELECT id FROM tramitacion.hito WHERE comunidad = %s)",
            (comunidad,),
        )
        for tabla in ("hito", "regla", "condicion", "norma"):
            cur.execute(f"DELETE FROM tramitacion.{tabla} WHERE comunidad = %s", (comunidad,))


def volcar_ficha(conn, ficha: dict) -> dict[str, int]:
    """Guarda una comunidad entera y devuelve cuántas filas quedaron de cada cosa."""
    comunidad = ficha["comunidad"]
    _borrar_comunidad(conn, comunidad)
    ids: dict[str, int] = {}

    with conn.cursor() as cur:
        for norma in ficha["normas"]:
            cur.execute(
                """INSERT INTO tramitacion.norma
                   (comunidad, titulo, boletin, url, objeto, verificacion, estado,
                    motivo_estado, verificado_en)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (
                    comunidad, norma["titulo"], norma["boletin"], norma["url"],
                    norma.get("objeto"), norma["verificacion"], norma.get("estado", "vigente"),
                    norma.get("motivo_estado"), ficha.get("verificado_en"),
                ),
            )
            ids[norma["clave"]] = cur.fetchone()[0]

        for regla in ficha["reglas"]:
            cur.execute(
                """INSERT INTO tramitacion.regla
                   (comunidad, consecuencia, tecnologia, potencia_min_mw, potencia_max_mw,
                    superficie_min_ha, superficie_max_ha, norma_id, articulo)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    comunidad, regla["consecuencia"], regla.get("tecnologia"),
                    regla.get("potencia_min_mw"), regla.get("potencia_max_mw"),
                    regla.get("superficie_min_ha"), regla.get("superficie_max_ha"),
                    ids[regla["norma"]], regla["articulo"],
                ),
            )

        for hito in ficha["hitos"]:
            aplica = hito.get("aplica_a") or []
            cur.execute(
                """INSERT INTO tramitacion.hito
                   (comunidad, nombre, orden, plazo_legal_meses, silencio, norma_id,
                    articulo, aplica_a)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (
                    comunidad, hito["nombre"], hito["orden"], hito.get("plazo_legal_meses"),
                    hito.get("silencio"), ids[hito["norma"]], hito["articulo"],
                    ",".join(aplica) or None,
                ),
            )
            hito_id = cur.fetchone()[0]
            for entregable in hito.get("entregables", []):
                cur.execute(
                    """INSERT INTO tramitacion.entregable
                       (hito_id, nombre, descripcion, obligatorio, articulo)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (
                        hito_id, entregable["nombre"], entregable["descripcion"],
                        entregable.get("obligatorio", True), entregable.get("articulo"),
                    ),
                )

        for condicion in ficha["condiciones"]:
            cur.execute(
                """INSERT INTO tramitacion.condicion
                   (comunidad, tipo, descripcion, tecnologia, valor, unidad, bloqueante,
                    norma_id, articulo, vigente_hasta)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    comunidad, condicion["tipo"], condicion["descripcion"],
                    condicion.get("tecnologia"), condicion.get("valor"),
                    condicion.get("unidad"), condicion.get("bloqueante", False),
                    ids[condicion["norma"]], condicion["articulo"],
                    condicion.get("vigente_hasta"),
                ),
            )

    conn.commit()
    return {
        "normas": len(ficha["normas"]),
        "reglas": len(ficha["reglas"]),
        "hitos": len(ficha["hitos"]),
        "condiciones": len(ficha["condiciones"]),
    }


def volcar_todas(conn) -> dict[str, dict[str, int]]:
    return {ficha["comunidad"]: volcar_ficha(conn, ficha) for ficha in fichas()}
