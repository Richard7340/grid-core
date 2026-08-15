"""Declaración de cada distribuidora. Añadir una nueva es añadir una entrada aquí."""

from dataclasses import dataclass


@dataclass
class Fuente:
    codigo: str
    nombre: str
    pagina_generacion: str
    pagina_demanda: str
    base: str
    # Algunas fuentes rechazan a quien no parezca un navegador. Ver CABECERAS_NAVEGADOR
    # en ingesta/descarga.py: por qué es legítimo y por qué no se abusa.
    exige_navegador: bool = False


FUENTES = {
    "R1-001": Fuente(
        codigo="R1-001",
        nombre="i-DE",
        # Verificado el 15 de agosto de 2026: ambas páginas responden 200 y publican los
        # 12 periodos de 2025-09 a 2026-08, en PDF, CSV y XLSX.
        #
        # Aquí estuvo escrito que "su web está caída". Era falso: va detrás de Akamai
        # Bot Manager, que devuelve 503 a quien no parezca un navegador — y bloquea por
        # IP a quien martillea, que fue lo que pasó. Con las cabeceras adecuadas y una
        # visita al mes, entra sin problema.
        pagina_generacion="https://www.i-de.es/conexion-red-electrica/produccion-energia/mapa-capacidad-acceso",
        pagina_demanda="https://www.i-de.es/conexion-red-electrica/suministro-electrico/mapa-capacidad-consumo",
        base="https://www.i-de.es",
        exige_navegador=True,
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
