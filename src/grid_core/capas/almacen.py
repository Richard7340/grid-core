"""El catálogo de capas, volcado a la base para que lo consulten el mapa y el agente.

La fuente que manda es `config/capas.json`: se versiona en git, se lee a mano y guarda
lo que respondió cada servidor. Esto es su copia consultable, y por eso se **sincroniza**
en vez de editarse.

Se vuelca entero, también lo que no funciona: los servicios caídos con su motivo y las
capas sin fuente pública. Un catálogo que solo guarda lo que va bien lleva a dar por
consultado lo que nunca se miró.
"""

from grid_core.capas.catalogo import Entrada

SQL_SERVICIO = """
INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, protocolo,
                            fuente_documental, estado, version, titulo, detalle,
                            verificado_en)
VALUES (%(id)s, %(organismo)s, %(ambito)s, %(tema)s, %(severidad)s, %(url)s,
        %(protocolo)s, %(fuente_documental)s, %(estado)s, %(version)s, %(titulo)s,
        %(detalle)s, %(verificado_en)s)
ON CONFLICT (id) DO UPDATE SET
    organismo = EXCLUDED.organismo,
    ambito = EXCLUDED.ambito,
    tema = EXCLUDED.tema,
    severidad = EXCLUDED.severidad,
    url = EXCLUDED.url,
    protocolo = EXCLUDED.protocolo,
    fuente_documental = EXCLUDED.fuente_documental,
    estado = EXCLUDED.estado,
    version = EXCLUDED.version,
    titulo = EXCLUDED.titulo,
    detalle = EXCLUDED.detalle,
    verificado_en = EXCLUDED.verificado_en
"""

SQL_CAPA = """
INSERT INTO capas.capa (servicio_id, nombre, titulo, temas)
VALUES (%(servicio_id)s, %(nombre)s, %(titulo)s, %(temas)s)
ON CONFLICT (servicio_id, nombre) DO UPDATE SET
    titulo = EXCLUDED.titulo,
    temas = EXCLUDED.temas
"""


def sincronizar(conn, catalogo: list[Entrada]) -> int:
    """Deja la base igual que el catálogo. Se puede ejecutar tantas veces como haga falta.

    Las capas que ya no publica un servicio se borran: si la administración retira una,
    no puede quedarse aquí de fantasma haciéndonos creer que seguimos cubiertos.
    """
    with conn.cursor() as cur:
        for entrada in catalogo:
            cur.execute(SQL_SERVICIO, {
                "id": entrada.id,
                "organismo": entrada.organismo,
                "ambito": entrada.ambito,
                "tema": entrada.tema,
                "severidad": entrada.severidad,
                "url": entrada.url,
                "protocolo": entrada.protocolo,
                "fuente_documental": entrada.fuente_documental,
                "estado": entrada.estado,
                "version": entrada.version,
                "titulo": entrada.titulo,
                "detalle": entrada.detalle,
                "verificado_en": entrada.verificado_en,
            })

            nombres = [capa["nombre"] for capa in entrada.capas]
            cur.execute(
                "DELETE FROM capas.capa WHERE servicio_id = %s AND NOT (nombre = ANY(%s))",
                (entrada.id, nombres),
            )
            for capa in entrada.capas:
                cur.execute(SQL_CAPA, {
                    "servicio_id": entrada.id,
                    "nombre": capa["nombre"],
                    "titulo": capa.get("titulo", ""),
                    "temas": list(capa.get("temas", [])),
                })

    conn.commit()
    return len(catalogo)


def capas_para(conn, tema: str, ambito: str) -> list[dict]:
    """Qué consultar para un tema en un sitio, con la autonómica por delante.

    Devuelve solo capas de servicios vivos, y en el orden en que hay que preferirlas:
    primero la de la propia comunidad, que es la que maneja quien autoriza el proyecto,
    y después la nacional que cubre el hueco.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT s.id, s.ambito, s.url, s.protocolo, s.organismo, c.nombre, c.titulo
            FROM capas.servicio s
            JOIN capas.capa c ON c.servicio_id = s.id
            WHERE s.estado = 'vivo'
              AND %s = ANY(c.temas)
              AND s.ambito IN (%s, 'nacional')
            ORDER BY (s.ambito = 'nacional'), s.id, c.nombre
            """,
            (tema, ambito),
        )
        return [
            {
                "servicio": fila[0],
                "origen": "nacional" if fila[1] == "nacional" else "autonomico",
                "url": fila[2],
                "protocolo": fila[3],
                "organismo": fila[4],
                "capa": fila[5],
                "titulo": fila[6],
            }
            for fila in cur.fetchall()
        ]
