"""Carga masiva de edificios de Catastro, municipio a municipio.

Son unos 8.100 municipios contra un servicio público gratuito, así que este comando va con
cortesía: pausa entre descargas, y la posibilidad de saltarse lo que ya está cargado en vez
de volver a pedirlo. Bajar España entera de una sentada sería a la vez lento y grosero.

La carga se puede acotar por provincia o por lista de municipios, que es lo normal: casi
nunca hace falta el país entero, hace falta la zona donde hay capacidad de red.
"""

import time
from dataclasses import dataclass, field

from grid_core.catastro.atom import municipios_de, provincias
from grid_core.ingesta.catastro import ingerir_municipio

# Pausa entre municipios. No hay límite documentado, pero pedir 8.100 ficheros sin respirar
# a un servicio gratuito es abusar aunque nadie lo prohíba.
PAUSA_SEGUNDOS = 0.5


@dataclass
class ResumenCarga:
    municipios: int = 0
    edificios: int = 0
    industriales: int = 0
    saltados: int = 0
    # Un municipio que falla no puede tumbar la carga de la provincia: se anota y se sigue.
    fallidos: list = field(default_factory=list)


def _ya_cargado(conn, codigo: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM catastro.edificio WHERE municipio = %s LIMIT 1", (codigo,)
        )
        return cur.fetchone() is not None


def cargar_provincia(
    conn, codigo_provincia: str, rehacer: bool = False, limite: int | None = None,
    pausa: float = PAUSA_SEGUNDOS,
) -> ResumenCarga:
    """Todos los municipios de una provincia.

    `rehacer` vuelve a pedir lo ya cargado; sin él se salta, que es lo sensato cuando la
    carga se interrumpe a mitad y hay que retomarla.
    """
    resumen = ResumenCarga()

    objetivo = next((p for p in provincias() if p.codigo == codigo_provincia), None)
    if objetivo is None:
        raise KeyError(f"provincia desconocida: '{codigo_provincia}'")
    if objetivo.foral:
        raise ValueError(
            f"{objetivo.nombre} es territorio foral: su catastro se publica en un servicio "
            f"propio ({objetivo.url}) con otro formato, y este ingestor no lo lee."
        )

    lista = municipios_de(objetivo)
    if limite:
        lista = lista[:limite]

    for municipio in lista:
        if not rehacer and _ya_cargado(conn, municipio.codigo):
            resumen.saltados += 1
            continue
        try:
            parcial = ingerir_municipio(conn, municipio.codigo, municipio.url)
            conn.commit()
            resumen.municipios += 1
            resumen.edificios += parcial.guardados
            resumen.industriales += parcial.industriales
        except Exception as error:
            conn.rollback()
            resumen.fallidos.append(f"{municipio.codigo} {municipio.nombre}: {type(error).__name__}")
        time.sleep(pausa)

    return resumen
