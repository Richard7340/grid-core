"""El ingestor de Catastro: llenar la única fuente vacía del sistema.

La superficie disponible era el criterio apagado por no tener datos, y sin él el motor no
puede decidir si un proyecto cabe en un sitio. Esto lo llena, y de paso deja lo necesario
para derivar los polígonos industriales agrupando huellas.

Tres decisiones que condicionan todo lo demás:

- **Se guarda en 4326, como el resto del sistema.** Catastro publica en proyección métrica
  (25829, 25830 o 25831 según el huso). Tener la mitad de las capas en un sistema y la otra
  mitad en otro es la receta para un cruce espacial que falla sin avisar, que es justo el
  modo de error que este proyecto lleva toda la sesión persiguiendo.

- **El área se calcula ANTES de transformar**, sobre las coordenadas métricas originales.
  Hacerlo después, sobre grados, daría números sin sentido físico. Y es la cubierta, el
  área del polígono, nunca la superficie construida que publica Catastro.

- **Se cuenta lo que se descarta.** Un edificio sin geometría no se cuela en silencio.
"""

import io
import zipfile
from dataclasses import dataclass

from grid_core.catastro.atom import RespuestaNoEsFichero, descargar, variantes_de
from grid_core.catastro.edificio import area_de_cubierta_m2, leer_edificios_gml

# Catastro publica en el huso que corresponda; el número va en el propio fichero, pero
# 25830 cubre la mayor parte de España peninsular y es el que se usa si no se puede leer.
SRS_POR_DEFECTO = 25830


@dataclass
class ResumenCatastro:
    """Qué ha entrado y qué se ha quedado fuera."""

    municipio: str
    leidos: int = 0
    guardados: int = 0
    # Sin contorno no hay huella ni cubierta: no se puede guardar, pero sí contar. El
    # silencio en una ingesta es lo que hace que falten datos sin que nadie lo sepa.
    sin_geometria: int = 0

    @property
    def industriales(self) -> int:
        return self._industriales

    _industriales: int = 0


def _srid_de(srs: str) -> int:
    """El código EPSG que declara el fichero, o el habitual si no se puede leer.

    Viene como «urn:ogc:def:crs:EPSG::25830», así que se coge lo que va detrás de los dos
    puntos finales.
    """
    if not srs:
        return SRS_POR_DEFECTO
    ultimo = srs.rsplit(":", 1)[-1]
    return int(ultimo) if ultimo.isdigit() else SRS_POR_DEFECTO


def _anillo_wkt(puntos: list) -> str:
    """Un anillo cerrado en WKT. La fórmula y PostGIS necesitan el cierre explícito."""
    p = list(puntos)
    if p[0] != p[-1]:
        p.append(p[0])
    return "(" + ",".join(f"{x} {y}" for x, y in p) + ")"


def _wkt_del_contorno(contorno: list) -> str:
    """La huella entera como MULTIPOLYGON: todas las partes, cada una con sus huecos.

    Era un `POLYGON` de un solo anillo, y por ahí se perdía lo mismo que perdía el parser:
    una nave con cuerpos anexos entraba en la base como si fuera solo el primero. Los
    patios van como anillos INTERIORES del polígono al que pertenecen, que es como PostGIS
    entiende un hueco; meterlos como polígonos aparte los convertiría en superficie útil.
    """
    partes = []
    for parte in contorno:
        anillos = [_anillo_wkt(parte.exterior)]
        anillos += [_anillo_wkt(hueco) for hueco in parte.interiores]
        partes.append("(" + ",".join(anillos) + ")")
    return "MULTIPOLYGON(" + ",".join(partes) + ")"


def _gml_de_edificios(datos: bytes) -> str | None:
    """El fichero de edificios dentro del ZIP del municipio."""
    archivo = zipfile.ZipFile(io.BytesIO(datos))
    nombre = next((n for n in archivo.namelist() if n.endswith("building.gml")), None)
    if nombre is None:
        return None
    return archivo.read(nombre).decode("utf-8", errors="replace")


def ingerir_municipio(conn, codigo: str, url: str) -> ResumenCatastro:
    """Descarga un municipio de Catastro y deja sus edificios en la base.

    Es idempotente: borra los del municipio antes de escribir. Catastro republica y una
    carga repetida no puede acumular duplicados.
    """
    resumen = ResumenCatastro(municipio=codigo)

    datos = None
    for candidata in variantes_de(url):
        try:
            datos = descargar(candidata)
            break
        except RespuestaNoEsFichero:
            continue
    if datos is None:
        raise RespuestaNoEsFichero(
            f"ninguna variante de la URL devolvió un fichero: {url}"
        )

    gml = _gml_de_edificios(datos)
    if gml is None:
        return resumen

    edificios = leer_edificios_gml(gml)
    resumen.leidos = len(edificios)

    with conn.cursor() as cur:
        cur.execute("DELETE FROM catastro.edificio WHERE municipio = %s", (codigo,))

        for e in edificios:
            if not e.contorno:
                resumen.sin_geometria += 1
                continue

            srid = _srid_de(e.srs)
            cur.execute(
                """
                INSERT INTO catastro.edificio
                    (referencia, municipio, uso, construida_m2, cubierta_m2, geom)
                VALUES (
                    %s, %s, %s, %s, %s,
                    ST_Transform(ST_SetSRID(ST_GeomFromText(%s), %s), 4326)
                )
                ON CONFLICT (referencia) DO UPDATE SET
                    uso = EXCLUDED.uso,
                    construida_m2 = EXCLUDED.construida_m2,
                    cubierta_m2 = EXCLUDED.cubierta_m2,
                    geom = EXCLUDED.geom,
                    cargado_en = now()
                """,
                (
                    e.referencia, codigo, e.uso, e.superficie_construida_m2,
                    # El área se calcula sobre las coordenadas MÉTRICAS originales, antes
                    # de pasar a grados: al revés daría millonésimas sin sentido.
                    area_de_cubierta_m2(e),
                    _wkt_del_contorno(e.contorno), srid,
                ),
            )
            resumen.guardados += 1
            if e.uso == "3_industrial":
                resumen._industriales += 1

    return resumen
