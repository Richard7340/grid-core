"""Traerse las geometrías de una capa oficial a PostGIS, por recuadros.

Por qué por recuadros y no de una vez: pedir España entera de golpe son cientos de
megas en una sola respuesta, y muchos servidores la cortan a medias sin decirlo. Y por
qué traerlas y no consultar en vivo: cruzar 7.607 subestaciones contra una docena de
capas son decenas de miles de peticiones a servicios públicos, cada vez que se quiera
repasar el mapa.

Con la geometría en casa el cruce es local, instantáneo, y da **la distancia** a la
afección en lugar de un sí o un no. La distancia es lo que separa "inviable" de "cuesta
200.000 euros más de línea".

Esto es para cribar. Para emitir un informe se vuelve a confirmar contra la fuente
oficial en ese momento, que es donde el dato manda.
"""

import json
from dataclasses import dataclass, field

import httpx

AGENTE = {"User-Agent": "grid-core/0.1 (descarga de capas oficiales para prefactibilidad)"}

# Recuadro que cubre la España peninsular y Baleares, y otro para Canarias.
RECUADROS_ESPANA = ((-9.6, 35.8, 4.6, 44.0), (-18.3, 27.5, -13.3, 29.5))


@dataclass
class ResumenDescarga:
    capa: str
    recuadros: int = 0
    elementos: int = 0
    guardados: int = 0
    incidencias: list[str] = field(default_factory=list)

    @property
    def completa(self) -> bool:
        """Sin incidencias, la capa está entera. Con ellas, hay trozos de España sin traer
        y no se puede dar por cribada una zona que no se descargó."""
        return not self.incidencias


def rejilla(recuadro: tuple[float, float, float, float], paso: float) -> list[tuple]:
    """Parte un recuadro en celdas de `paso` grados."""
    x0, y0, x1, y1 = recuadro
    celdas = []
    y = y0
    while y < y1:
        x = x0
        while x < x1:
            celdas.append((x, y, min(x + paso, x1), min(y + paso, y1)))
            x += paso
        y += paso
    return celdas


def _pedir(url: str, capa: str, celda: tuple, tiempo_maximo: float) -> list[dict]:
    parametros = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": capa,
        "outputFormat": "application/json",
        "srsName": "EPSG:4326",
        "CQL_FILTER": f"BBOX(geom,{celda[0]},{celda[1]},{celda[2]},{celda[3]},'EPSG:4326')",
    }
    with httpx.Client(timeout=tiempo_maximo, follow_redirects=True, headers=AGENTE, verify=False) as c:
        respuesta = c.get(url, params=parametros)

    if respuesta.status_code != 200:
        raise RuntimeError(f"HTTP {respuesta.status_code}")
    documento = respuesta.json()
    return documento.get("features", [])


SQL_GUARDAR = """
INSERT INTO capas.geometria (servicio_id, capa, gid, nombre, propiedades, geom)
VALUES (%(servicio_id)s, %(capa)s, %(gid)s, %(nombre)s, %(propiedades)s,
        ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_GeomFromGeoJSON(%(geom)s)), 3)))
ON CONFLICT (servicio_id, capa, gid) DO UPDATE SET
    nombre = EXCLUDED.nombre,
    propiedades = EXCLUDED.propiedades,
    geom = EXCLUDED.geom,
    descargado_en = now()
"""


def descargar_capa(
    conn,
    servicio_id: str,
    url: str,
    capa: str,
    paso: float = 2.0,
    tiempo_maximo: float = 180.0,
    campo_nombre: str = "nombre",
    espera: float = 1.0,
) -> ResumenDescarga:
    """Baja una capa entera recuadro a recuadro y la guarda.

    Las geometrías se pasan por ST_MakeValid: los polígonos oficiales traen a menudo
    anillos que se cruzan, y PostGIS rechaza medir áreas sobre ellos. Y se extraen solo
    los polígonos, porque al corregir una geometría rota pueden salir líneas sueltas que
    no representan superficie.
    """
    import time

    resumen = ResumenDescarga(capa=capa)

    for recuadro in RECUADROS_ESPANA:
        for celda in rejilla(recuadro, paso):
            resumen.recuadros += 1
            try:
                elementos = _pedir(url, capa, celda, tiempo_maximo)
            except Exception as error:
                resumen.incidencias.append(f"{celda}: {type(error).__name__} {str(error)[:60]}")
                continue

            resumen.elementos += len(elementos)
            with conn.cursor() as cur:
                for elemento in elementos:
                    propiedades = elemento.get("properties") or {}
                    if not elemento.get("geometry"):
                        continue
                    cur.execute(SQL_GUARDAR, {
                        "servicio_id": servicio_id,
                        "capa": capa,
                        "gid": str(elemento.get("id") or propiedades.get("id") or ""),
                        "nombre": propiedades.get(campo_nombre),
                        "propiedades": json.dumps(propiedades, ensure_ascii=False, default=str),
                        "geom": json.dumps(elemento["geometry"]),
                    })
                    resumen.guardados += 1
            conn.commit()
            time.sleep(espera)  # es un servicio público, no se martillea

    return resumen
