"""Qué capas sirve de verdad cada canal vectorial, y con qué referencia se piden.

Un servicio puede publicar doscientas capas por WMS y solo veinte por WFS. Las únicas
descargables o intersecables son esas veinte, así que inventariar el WMS y darlo por
descargable lleva a planificar sobre capas que no existen por ese canal.

Hace falta algo más que el nombre. Para consultar un ArcGIS la petición va a
`/MapServer/{id}/query`, con el índice numérico de la capa: sin ese número el canal está
localizado pero no se puede usar. Por eso cada capa se guarda con su `ref`, que es lo que
de verdad se manda al servidor, y no solo con su título bonito.
"""

import json
from dataclasses import dataclass
from xml.etree import ElementTree

from grid_core.capas.temas import clasificar


@dataclass(frozen=True)
class CapaVectorial:
    """Una capa que se puede pedir, con la referencia exacta que entiende su servidor."""

    ref: str
    titulo: str


def capas_de_wfs(cuerpo: bytes) -> list[CapaVectorial]:
    """Los tipos de entidad que declara un WFS en sus capacidades."""
    try:
        raiz = ElementTree.fromstring(cuerpo)
    except ElementTree.ParseError:
        return []

    capas = []
    for tipo in raiz.iter():
        if not tipo.tag.endswith("FeatureType"):
            continue
        nombre = titulo = ""
        for hijo in tipo:
            if hijo.tag.endswith("}Name") or hijo.tag == "Name":
                nombre = (hijo.text or "").strip()
            elif hijo.tag.endswith("}Title") or hijo.tag == "Title":
                titulo = (hijo.text or "").strip()
        if nombre:
            capas.append(CapaVectorial(ref=nombre, titulo=titulo or nombre))
    return capas


def capas_de_arcgis(cuerpo: bytes) -> list[CapaVectorial]:
    """Las capas de un servicio ArcGIS, quedándose solo con las que tienen geometría.

    Un raster no tiene nada que intersecar: cuenta lo mismo que una imagen WMS. Colarlo
    en el inventario de lo descargable haría creer que esa capa recorta superficie, y en
    el análisis saldría un cruce vacío con toda la pinta de un «aquí no hay afección».
    """
    try:
        datos = json.loads(cuerpo)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return []

    capas = []
    for capa in datos.get("layers") or []:
        tipo = (capa.get("type") or "").lower()
        if "raster" in tipo or "image" in tipo:
            continue
        if capa.get("id") is None:
            continue
        nombre = capa.get("name") or str(capa["id"])
        capas.append(CapaVectorial(ref=str(capa["id"]), titulo=nombre))
    return capas


@dataclass
class ResumenInventario:
    servicios: int = 0
    capas: int = 0
    sin_capas: int = 0
    con_tema: int = 0


def inventariar_canales(conn, solo: str | None = None, pedir=None) -> ResumenInventario:
    """Recorre los canales vectoriales conocidos y apunta qué capas sirve cada uno."""
    from grid_core.capas.vectorial import _pedir_por_red

    pedir = pedir or _pedir_por_red
    resumen = ResumenInventario()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, url_vectorial, protocolo_vectorial FROM capas.servicio "
            "WHERE vectorial_estado = 'con_canal' AND (%s::text IS NULL OR id = %s) "
            "ORDER BY id",
            (solo, solo),
        )
        servicios = cur.fetchall()

    for servicio_id, url, protocolo in servicios:
        resumen.servicios += 1
        estado, cuerpo = pedir(url, protocolo)
        if estado != 200:
            resumen.sin_capas += 1
            continue

        capas = (
            capas_de_arcgis(cuerpo) if protocolo == "ArcGIS-REST" else capas_de_wfs(cuerpo)
        )
        if not capas:
            resumen.sin_capas += 1
            continue

        with conn.cursor() as cur:
            for capa in capas:
                temas = sorted(clasificar(capa.ref, capa.titulo))
                resumen.capas += 1
                if temas:
                    resumen.con_tema += 1
                cur.execute(
                    "INSERT INTO capas.capa_vectorial (servicio_id, ref, titulo, temas) "
                    "VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (servicio_id, ref) DO UPDATE SET "
                    "titulo = EXCLUDED.titulo, temas = EXCLUDED.temas",
                    (servicio_id, capa.ref, capa.titulo, temas),
                )
        conn.commit()

    return resumen
