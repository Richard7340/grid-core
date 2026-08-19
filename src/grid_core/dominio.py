"""Entidades del dominio. Sin dependencias de base de datos."""

from typing import Literal

from pydantic import BaseModel, Field

PATRON_PERIODO = r"^\d{4}-\d{2}$"


class NudoRdt(BaseModel):
    id: str
    nombre: str
    tension_kv: float | None = None
    ccaa: str | None = None
    nudo_cero: bool = False
    limitado_scc: bool = False
    lat: float | None = None
    lon: float | None = None
    # De dónde sale la coordenada, porque REE no publica la posición de sus nudos y
    # todas las que tenemos son reconstruidas. Sin esto, un punto derivado de
    # OpenStreetMap y el centro de masas de 88 subestaciones se parecen demasiado.
    coord_origen: str | None = None
    coord_muestras: int | None = None

    @property
    def tiene_coordenadas(self) -> bool:
        return self.lat is not None and self.lon is not None

    @property
    def coordenada_es_puntual(self) -> bool:
        """Si la coordenada señala un sitio, o es el promedio de una comarca entera.

        Solo lo puntual sirve para dibujar el anillo de prospección: el centroide de
        varias subestaciones no está en el nudo, está entre ellas.
        """
        if not self.tiene_coordenadas:
            return False
        return self.coord_muestras == 1


class Subestacion(BaseModel):
    id: str
    distribuidora: str
    nombre: str
    codigo: str | None = None
    tension_kv: float | None = None
    municipio: str | None = None
    provincia: str | None = None
    ccaa: str | None = None
    nudo_rdt_id: str | None = None
    nudo_rdt_declarado: str | None = None
    lat: float | None = None
    lon: float | None = None
    utm_x: float | None = None
    utm_y: float | None = None
    huso_utm: int | None = None

    @property
    def tiene_coordenadas(self) -> bool:
        return self.lat is not None and self.lon is not None


class Capacidad(BaseModel):
    entidad_id: str
    entidad_tipo: Literal["rdt", "rdd"]
    periodo: str = Field(pattern=PATRON_PERIODO)
    servicio: Literal["gen", "dem"]
    # La posición dentro de la subestación: el identificador oficial del punto de
    # conexión cuando la distribuidora lo publica. Vacío en las fuentes que traen una
    # sola fila por subestación y nivel de tensión.
    posicion: str = ""
    posicion_nombre: str | None = None
    disponible_mw: float | None = None
    ocupada_mw: float | None = None
    comprometida_mw: float | None = None
    pendientes_mw: float | None = None
    posiciones_ocupadas: int | None = None
    posiciones_libres: int | None = None
    viabilidad_fisica: str | None = None
    estado_nudo: str | None = None
    nudo_cero: bool | None = None
    limitado_scc: bool | None = None


class CapacidadRdt(BaseModel):
    """Capacidad de un nudo de transporte, en los términos de REE.

    `margen_*` es lo que de verdad se puede solicitar; `limitante_*` dice qué lo
    está frenando (criterio estático, dinámico o de cortocircuito).
    """

    nudo_id: str
    periodo: str = Field(pattern=PATRON_PERIODO)
    servicio: Literal["generacion", "almacenamiento"]
    margen_mges_mw: float | None = None
    margen_mpe_mw: float | None = None
    limitante_mges: str | None = None
    limitante_mpe: str | None = None
    otorgada_mw: float | None = None
    en_curso_mw: float | None = None
    libre_rdt_mges_mw: float | None = None
    libre_rdt_mpe_mw: float | None = None
    libre_rdd_mges_mw: float | None = None
    libre_rdd_mpe_mw: float | None = None


class ZonaRdt(BaseModel):
    """Bolsa de capacidad compartida entre varios nudos de transporte."""

    id: str
    periodo: str = Field(pattern=PATRON_PERIODO)
    criterio: str
    capacidad_mw: float | None = None
    margen_mw: float | None = None
    nudos: list[str] = Field(default_factory=list)


class MargenCriterioRdt(BaseModel):
    """Margen que deja cada criterio técnico en un nudo."""

    nudo_id: str
    periodo: str = Field(pattern=PATRON_PERIODO)
    wscr_mw: float | None = None
    estatico_generacion_mw: float | None = None
    estatico_almacenamiento_mw: float | None = None
    dinamico_mw: float | None = None
