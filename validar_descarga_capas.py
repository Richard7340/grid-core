"""Prueba de humo del pipeline de descarga de capas, en vivo y contra una base de PRUEBA.

Antes del volcado nacional (~800 capas) conviene comprobar, con red de verdad pero
sobre una celda diminuta, que las dos familias de servicios que hay en el catalogo entran
por el mismo pipeline y aterrizan en EPSG:4326:

  - un GeoServer/WFS que sirve GeoJSON (montes del IEPNB, MultiPolygon), y
  - un ArcGIS REST cuya geometria nativa esta en UTM (chsegura, EPSG:25830).

La comprobacion que importa no es "entraron filas" sino "las coordenadas caen dentro de
Espana y NO son metros UTM". Un ArcGIS mal pedido (sin outSR=4326) devolveria cientos de
miles, ST_GeomFromGeoJSON los guardaria como grados y nadie se enteraria hasta el analisis.

Escribe SOLO en una base cuyo nombre contenga "test" (misma salvaguarda que la suite).
NO lanza el volcado nacional: descarga una unica celda por servicio.

    GRID_DSN=postgresql://gridcore:gridcore@localhost:5434/gridcore_test \\
        python validar_descarga_capas.py
"""

import os

from grid_core.capas.descarga_geom import SQL_GUARDAR, _pedir
from grid_core.db import conectar
from grid_core.migraciones import aplicar_esquema

# Espana peninsular + Baleares + Canarias, con holgura. Fuera de aqui = no es 4326.
LON_MIN, LON_MAX = -19.0, 5.0
LAT_MIN, LAT_MAX = 27.0, 44.0

# (id, organismo, url, protocolo, capa, celda diminuta donde se sabe que hay geometria)
MUESTRA = [
    (
        "val_montes_wfs",
        "MITECO / IEPNB",
        "https://geoserver.iepnb.es/geoserver/propiedad_montes/wfs",
        "WFS",
        "propiedad_montes:propiedad_montes",
        (-4.5, 43.0, -4.4, 43.1),
    ),
    (
        "val_chsegura_arcgis",
        "CH Segura",
        "https://www.chsegura.es/arcgis/rest/services/ZONAS_INUNDABLES/"
        "Zonas_inundables_2025_zfp_determinadas_arpsis/MapServer",
        "ArcGIS-REST",
        "0",
        (-1.5, 37.9, -1.3, 38.1),
    ),
]

SQL_SERVICIO = """
INSERT INTO capas.servicio (id, organismo, ambito, tema, severidad, url, protocolo)
VALUES (%(id)s, %(organismo)s, 'nacional', 'validacion', 'informativo', %(url)s, %(protocolo)s)
ON CONFLICT (id) DO UPDATE SET url = EXCLUDED.url, protocolo = EXCLUDED.protocolo
"""

SQL_LIMITES = """
SELECT count(*), min(ST_XMin(geom)), max(ST_XMax(geom)),
                 min(ST_YMin(geom)), max(ST_YMax(geom)), max(ST_SRID(geom))
FROM capas.geometria WHERE servicio_id = %s
"""


def main() -> int:
    dsn = os.environ.get("GRID_DSN", "postgresql://gridcore:gridcore@localhost:5434/gridcore_test")
    base = dsn.rsplit("/", 1)[-1]
    if "test" not in base:
        raise SystemExit(
            f"Esta prueba escribe geometrias y solo corre contra una base de pruebas; "
            f"'{base}' no lleva 'test' en el nombre. Aborta para no tocar produccion."
        )

    problemas = []
    with conectar(dsn) as conn:
        aplicar_esquema(conn)
        conn.commit()

        for sid, organismo, url, protocolo, capa, celda in MUESTRA:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM capas.geometria WHERE servicio_id = %s", (sid,))
                cur.execute(SQL_SERVICIO, {"id": sid, "organismo": organismo, "url": url, "protocolo": protocolo})
            conn.commit()

            elementos = _pedir(url, capa, celda, 90.0, protocolo)
            with conn.cursor() as cur:
                guardados = 0
                for elemento in elementos:
                    propiedades = elemento.get("properties") or {}
                    if not elemento.get("geometry"):
                        continue
                    import json
                    cur.execute(SQL_GUARDAR, {
                        "servicio_id": sid, "capa": capa,
                        "gid": str(elemento.get("id") or propiedades.get("id") or guardados),
                        "nombre": propiedades.get("nombre"),
                        "propiedades": json.dumps(propiedades, ensure_ascii=False, default=str),
                        "geom": json.dumps(elemento["geometry"]),
                    })
                    guardados += 1
            conn.commit()

            with conn.cursor() as cur:
                cur.execute(SQL_LIMITES, (sid,))
                n, xmin, xmax, ymin, ymax, srid = cur.fetchone()

            dentro = (
                n and LON_MIN <= xmin <= LON_MAX and LON_MIN <= xmax <= LON_MAX
                and LAT_MIN <= ymin <= LAT_MAX and LAT_MIN <= ymax <= LAT_MAX
            )
            veredicto = "4326 OK (dentro de Espana)" if dentro else "SOSPECHOSO (fuera de rango / UTM?)"
            print(f"[{protocolo:11}] {sid}: {n} features, srid={srid}")
            if n:
                print(f"              x={xmin:.4f}..{xmax:.4f}  y={ymin:.4f}..{ymax:.4f}  -> {veredicto}")
            else:
                print("              sin features en la celda -> revisar celda/capa")
            if not dentro:
                problemas.append(sid)

    if problemas:
        print(f"\nFALLO: {problemas} no aterrizaron en 4326 dentro de Espana.")
        return 1
    print("\nOK: ambos protocolos entran por el pipeline y aterrizan en EPSG:4326.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
