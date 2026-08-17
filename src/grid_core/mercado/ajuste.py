"""De dónde saca el dinero un almacenamiento, además del arbitraje del mercado diario.

El motor solo veía el diario, y eso deja fuera buena parte del ingreso. En 2025 los
servicios de ajuste supusieron 15,78 €/MWh sobre la demanda frente a los 67,60 del
diario. Y el reparto sorprende: **el dinero grande está en restricciones técnicas**, no
en la banda de secundaria que todo el mundo nombra. 13,88 €/MWh contra 3,19, y creciendo
un 90% en un año.

Además, las restricciones son **locacionales**: dependen del nudo. Eso las convierte en la
pieza donde grid-core tiene ventaja, porque ya conoce la geografía de 5.739 nudos y un
modelo genérico no.

Dos reglas gobiernan el módulo, y las dos evitan prometer lo que no se puede cobrar:

- **El apilamiento tiene un límite físico, no jurídico.** No hay prohibición de participar
  en varios mercados a la vez; lo que no se puede es vender dos veces el mismo
  megavatio-hora. La reserva asignada obliga a ofertar esa energía, y las restricciones
  técnicas tienen prelación sobre lo reservable como banda. Sumar líneas sin restricción
  daría un ingreso que ningún activo puede capturar.

- **Los requisitos de entrada excluyen proyectos.** La barrera de la banda de secundaria no
  es el mínimo de 1 MW por unidad, son los 100 MW por PROVEEDOR. Un BESS de 10 MW no
  accede solo: necesita representante o cartera. Prometerle ese ingreso sin decirlo sería
  meterle en el modelo dinero que no va a ver.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[3] / "config" / "servicios_ajuste.json"

AVISO_APILAMIENTO = (
    "El apilamiento NO es una suma de líneas. El límite no es jurídico sino FÍSICO: el "
    "mismo megavatio-hora no se puede vender dos veces. La reserva asignada obliga a "
    "ofertar esa energía, y las restricciones técnicas tienen prelación sobre lo que se "
    "puede reservar como banda. Se modela como optimización de potencia y estado de carga "
    "en pasos de 15 minutos."
)


@dataclass
class Servicio:
    nombre: str
    obligatorio: bool | str
    retribuido: bool | str
    participa: list
    norma: str
    procedimiento_operacion: str = ""
    estado: str = "vigente"
    precio_medio_2025_eur_mwh: dict = field(default_factory=dict)
    energia_2025_gwh: dict = field(default_factory=dict)
    coste_demanda_2025_eur_mwh: float = 0.0
    potencia_minima_proveedor_mw: float | None = None
    potencia_minima_unidad_mw: float | None = None
    es_locacional: bool = False
    indicadores_esios: dict = field(default_factory=dict)
    nota: str = ""

    @property
    def paga(self) -> bool:
        """¿Genera ingreso? La primaria es obligatoria pero no retribuida."""
        return self.retribuido is True and self.estado == "vigente"


@dataclass
class Acceso:
    accesible: bool
    motivo: str


@dataclass
class Ingresos:
    tecnologia: str
    potencia_mw: float
    accesibles: list = field(default_factory=list)
    no_accesibles: list = field(default_factory=list)
    motivos: dict = field(default_factory=dict)
    aviso_de_apilamiento: str = AVISO_APILAMIENTO


def _catalogo() -> dict:
    return json.loads(FICHERO.read_text(encoding="utf-8"))


def servicios() -> list[Servicio]:
    return [
        Servicio(
            nombre=s["nombre"],
            obligatorio=s["obligatorio"],
            retribuido=s["retribuido"],
            participa=s.get("participa", []),
            norma=s["norma"],
            procedimiento_operacion=s.get("procedimiento_operacion", ""),
            estado=s.get("estado", "vigente"),
            precio_medio_2025_eur_mwh=s.get("precio_medio_2025_eur_mwh", {}),
            energia_2025_gwh=s.get("energia_2025_gwh", {}),
            coste_demanda_2025_eur_mwh=s.get("coste_demanda_2025_eur_mwh", 0.0),
            potencia_minima_proveedor_mw=s.get("potencia_minima_proveedor_mw"),
            potencia_minima_unidad_mw=s.get("potencia_minima_unidad_mw"),
            es_locacional=s.get("es_locacional", False),
            indicadores_esios=s.get("indicadores_esios", {}),
            nota=s.get("nota", ""),
        )
        for s in _catalogo()["servicios"]
    ]


def servicio(nombre: str) -> Servicio:
    for s in servicios():
        if s.nombre == nombre:
            return s
    raise KeyError(f"servicio desconocido: '{nombre}'")


def accesible_para(
    nombre: str, potencia_mw: float, via_representante: bool = False
) -> Acceso:
    """¿Puede este proyecto participar de verdad en este servicio?

    Distingue el mínimo por unidad (1 MW casi siempre) del mínimo por PROVEEDOR, que en la
    banda de secundaria son 100 MW y es lo que de verdad deja fuera a un proyecto pequeño.
    """
    s = servicio(nombre)

    if s.obligatorio is True:
        return Acceso(True, "Participación obligatoria: no hay barrera de entrada.")

    if s.potencia_minima_unidad_mw and potencia_mw < s.potencia_minima_unidad_mw:
        return Acceso(
            False,
            f"No alcanza el mínimo de {s.potencia_minima_unidad_mw} MW por unidad de "
            f"programación.",
        )

    if s.potencia_minima_proveedor_mw and potencia_mw < s.potencia_minima_proveedor_mw:
        if via_representante:
            return Acceso(
                True,
                f"Accede a través de un representante o de una cartera que alcance los "
                f"{s.potencia_minima_proveedor_mw} MW exigidos por proveedor.",
            )
        return Acceso(
            False,
            f"El proyecto no llega a los {s.potencia_minima_proveedor_mw} MW que se exigen "
            f"POR PROVEEDOR (sumando reserva a subir y a bajar). El mínimo de "
            f"{s.potencia_minima_unidad_mw} MW por unidad no basta: hay que entrar vía "
            f"representante o cartera.",
        )

    return Acceso(True, "Cumple los requisitos de entrada.")


def ingresos_potenciales(
    tecnologia: str, potencia_mw: float, via_representante: bool = False
) -> Ingresos:
    """Qué servicios puede cobrar de verdad este proyecto, y cuáles no.

    Se separan los accesibles de los que no lo son en vez de devolver una lista única: un
    ingreso que el proyecto no puede capturar no debe aparecer como si pudiera.
    """
    resultado = Ingresos(tecnologia=tecnologia, potencia_mw=potencia_mw)

    for s in servicios():
        if not s.paga:
            continue
        if tecnologia not in s.participa:
            continue

        acceso = accesible_para(s.nombre, potencia_mw, via_representante)
        resultado.motivos[s.nombre] = acceso.motivo
        if acceso.accesible:
            resultado.accesibles.append(s.nombre)
        else:
            resultado.no_accesibles.append(s.nombre)

    return resultado
