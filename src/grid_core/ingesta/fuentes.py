"""Declaración de cada distribuidora. Añadir una nueva es añadir una entrada aquí."""

from dataclasses import dataclass


@dataclass
class Fuente:
    codigo: str
    nombre: str
    pagina_generacion: str
    pagina_demanda: str
    base: str


FUENTES = {
    "R1-001": Fuente(
        codigo="R1-001",
        nombre="i-DE",
        # URLs confirmadas por Riky. NO se han podido verificar: i-de.es lleva desde el
        # 4 de agosto devolviendo 503 en TODO el dominio (incluido robots.txt), desde dos
        # redes distintas y con navegador real. No es un bloqueo dirigido a nosotros: es
        # su web. Se deja declarada para que el ciclo mensual la intente cada mes y entre
        # sola en cuanto levante; mientras, la cubre la CNMC.
        pagina_generacion="https://www.i-de.es/conexion-red-electrica/produccion-energia/mapa-capacidad-acceso",
        pagina_demanda="https://www.i-de.es/es/conexion-red-electrica/suministro-electrico/mapa-capacidad-consumo",
        base="https://www.i-de.es",
    ),
    "R1-299": Fuente(
        codigo="R1-299",
        nombre="e-distribución",
        pagina_generacion="https://www.edistribucion.com/es/red-electrica/nodos-capacidad-red/capacidad-generacion.html",
        pagina_demanda="https://www.edistribucion.com/es/red-electrica/nodos-capacidad-red/capacidad-demanda.html",
        base="https://www.edistribucion.com",
    ),
    "R1-002": Fuente(
        codigo="R1-002",
        nombre="UFD",
        pagina_generacion="https://www.ufd.es/generacion/",
        pagina_demanda="https://www.ufd.es/demanda/",
        base="https://www.ufd.es",
    ),
}
