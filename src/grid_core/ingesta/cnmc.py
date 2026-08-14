"""Servicio público de capacidad de la CNMC (ArcGIS FeatureServer).

Cubre lo que las tres distribuidoras sin web accesible no publican: i-DE (R1-001),
Viesgo (R1-005) y E-Redes (R1-008). i-DE lleva once días con su dominio entero
devolviendo 503; Viesgo y E-Redes publican normativa en PDF pero ningún CSV ni Excel
de capacidad.

El servicio no dice de qué periodo son sus datos: no hay campo ni tabla de fecha. Eso
se resuelve por comparación, en `grid_core.analisis.validacion_cruzada`.
"""

import json

from grid_core.ingesta.csv_distribuidora import _celda_a_texto
from grid_core.ingesta.descarga import descargar

BASE = "https://services9.arcgis.com/F9FmuOlj5xjEjPRZ/arcgis/rest/services"

SERVICIOS = {
    "gen": "Generacion_en_Distribucion",
    "dem": "Demanda_en_Distribucion",
}

# La capa 4 es la que trae la capacidad por subestación, para los dos servicios.
CAPA = 4

MAX_POR_PAGINA = 2000

GESTORES_SIN_WEB = {"R1-001", "R1-005", "R1-008"}


def url_consulta(servicio: str, gestor: str, offset: int) -> str:
    """URL de una página de resultados. Pura, sin red: fácil de testear."""
    return (
        f"{BASE}/{SERVICIOS[servicio]}/FeatureServer/{CAPA}/query"
        f"?where=GESTOR_RED%3D%27{gestor}%27"
        f"&outFields=*&returnGeometry=false"
        f"&resultOffset={offset}&resultRecordCount={MAX_POR_PAGINA}&f=json"
    )


def descargar_gestor(gestor: str, servicio: str = "gen") -> list[dict]:
    """Descarga todos los registros de un gestor, paginando de 2.000 en 2.000."""
    filas: list[dict] = []
    offset = 0

    while True:
        contenido = descargar(url_consulta(servicio, gestor, offset))
        datos = json.loads(contenido)
        pagina = [f["attributes"] for f in datos.get("features", [])]
        filas += pagina

        if len(pagina) < MAX_POR_PAGINA:
            break
        offset += MAX_POR_PAGINA

    return filas


def filas_a_texto(atributos: list[dict]) -> list[dict[str, str]]:
    """Los atributos del JSON al mismo formato que el resto del sistema espera.

    El servicio devuelve tipos nativos (0.59 como float, no como texto) y claves en
    mayúsculas. `numero()` interpreta las cadenas al estilo de los CSV españoles, donde
    el punto es separador de miles: pasar el float tal cual haría que 0.59 se leyera
    como 59. `_celda_a_texto` es la misma conversión que ya se usa para las celdas de
    los XLSX, por el mismo motivo.
    """
    return [
        {clave.lower(): _celda_a_texto(valor) for clave, valor in fila.items()}
        for fila in atributos
    ]
