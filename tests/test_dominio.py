import pytest
from pydantic import ValidationError

from grid_core.dominio import Capacidad, Subestacion


def test_subestacion_minima():
    sub = Subestacion(id="R1001_25740000", distribuidora="R1-001", nombre="AIALA")

    assert sub.lat is None
    assert sub.tiene_coordenadas is False


def test_subestacion_con_coordenadas():
    sub = Subestacion(
        id="R1001_25740000",
        distribuidora="R1-001",
        nombre="AIALA",
        lat=43.083669,
        lon=-3.011056,
    )

    assert sub.tiene_coordenadas is True


def test_capacidad_rechaza_servicio_desconocido():
    with pytest.raises(ValidationError):
        Capacidad(
            entidad_id="X",
            entidad_tipo="rdd",
            periodo="2025-12",
            servicio="inventado",
        )


def test_periodo_debe_ser_aaaa_mm():
    with pytest.raises(ValidationError):
        Capacidad(
            entidad_id="X",
            entidad_tipo="rdd",
            periodo="diciembre",
            servicio="gen",
        )
