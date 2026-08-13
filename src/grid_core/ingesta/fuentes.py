"""Declaración de cada distribuidora. Añadir una nueva es añadir una entrada aquí."""

from dataclasses import dataclass

from grid_core.ingesta.mapeo import MAPEOS, Mapeo


@dataclass
class Fuente:
    codigo: str
    nombre: str
    pagina_generacion: str
    pagina_demanda: str
    base: str
    mapeo: Mapeo


FUENTES = {
    "R1-299": Fuente(
        codigo="R1-299",
        nombre="e-distribución",
        pagina_generacion="https://www.edistribucion.com/es/red-electrica/nodos-capacidad-red/capacidad-generacion.html",
        pagina_demanda="https://www.edistribucion.com/es/red-electrica/nodos-capacidad-red/capacidad-demanda.html",
        base="https://www.edistribucion.com",
        mapeo=MAPEOS["R1-299"],
    ),
    "R1-002": Fuente(
        codigo="R1-002",
        nombre="UFD",
        pagina_generacion="https://www.ufd.es/en/generation-capacity/",
        pagina_demanda="https://www.ufd.es/en/demand-capacity/",
        base="https://www.ufd.es",
        mapeo=MAPEOS["R1-002"],
    ),
}
