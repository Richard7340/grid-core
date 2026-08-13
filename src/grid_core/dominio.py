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

    @property
    def tiene_coordenadas(self) -> bool:
        return self.lat is not None and self.lon is not None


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
    disponible_mw: float | None = None
    ocupada_mw: float | None = None
    comprometida_mw: float | None = None
    pendientes_mw: float | None = None
