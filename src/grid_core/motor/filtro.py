"""El filtro de oportunidades: de toda la red, las que cumplen tus criterios.

Es lo que se ve en el mapa. Coge los nudos con capacidad, les aplica los parámetros del
usuario y devuelve tres grupos, no dos:

- **viables**: cumplen
- **descartados**: no cumplen, y se dice por qué
- **sin determinar**: no se pudo comprobar algo bloqueante

El tercero existe a propósito. Un nudo cuyas capas no respondieron puede ser perfectamente
bueno, y meterlo entre los descartados sería perderlo sin que nadie se entere. Se muestra
aparte para que quien decide sepa que ahí hay algo que mirar a mano.
"""

from dataclasses import dataclass, field

from grid_core.analisis.criterio import Umbrales, Veredicto, evaluar
from grid_core.motor.parametros import Parametros


@dataclass
class Candidato:
    """Un nudo con lo que se sabe de él."""

    id: str
    nombre: str
    provincia: str
    ambito: str
    capacidad_mw: float
    superficie_libre_ha: float
    distancia_nudo_m: float
    bloqueantes_comprobados: bool
    bloqueantes_encontrados: tuple[str, ...] = ()
    tension_kv: float | None = None


@dataclass
class Evaluado:
    candidato: Candidato
    veredicto: Veredicto


@dataclass
class Resultado:
    viables: list[Evaluado] = field(default_factory=list)
    # Cumplen lo técnico pero no llegan a la rentabilidad pedida. No son un no: cambian
    # con el mercado o con una oferta mejor. Contarlos como viables hacía que subir la
    # TIR mínima no cambiara nada y pareciese que el filtro no funcionaba.
    marginales: list[Evaluado] = field(default_factory=list)
    descartados: list[Evaluado] = field(default_factory=list)
    sin_determinar: list[Evaluado] = field(default_factory=list)
    supuestos: str = ""

    def resumen(self) -> dict[str, int]:
        return {
            "viables": len(self.viables),
            "marginales": len(self.marginales),
            "descartados": len(self.descartados),
            "sin_determinar": len(self.sin_determinar),
        }


def filtrar(
    candidatos: list[Candidato],
    potencia_mw: float,
    parametros: Parametros,
    tir_por_candidato: dict[str, float] | None = None,
) -> Resultado:
    """Aplica los criterios del usuario a todos los nudos.

    `tir_por_candidato` es opcional: sin él, el veredicto llega hasta lo técnico y lo dice.
    """
    tires = tir_por_candidato or {}
    umbrales = Umbrales(
        tir_minima=parametros.tir_minima, holgura_suelo=parametros.holgura_suelo,
        modo=parametros.modo,
    )
    resultado = Resultado(supuestos=parametros.aviso_de_supuestos())

    for candidato in candidatos:
        veredicto = evaluar(
            tecnologia=parametros.tecnologia,
            potencia_mw=potencia_mw,
            capacidad_nudo_mw=candidato.capacidad_mw,
            superficie_libre_ha=candidato.superficie_libre_ha,
            distancia_nudo_m=candidato.distancia_nudo_m,
            tir=tires.get(candidato.id),
            bloqueantes_comprobados=candidato.bloqueantes_comprobados,
            bloqueantes_encontrados=candidato.bloqueantes_encontrados,
            umbrales=umbrales,
        )

        evaluado = Evaluado(candidato, veredicto)
        if veredicto.decision == "sin_determinar":
            resultado.sin_determinar.append(evaluado)
        elif veredicto.decision == "marginal":
            resultado.marginales.append(evaluado)
        elif veredicto.decision in ("viable", "viable_tecnicamente"):
            resultado.viables.append(evaluado)
        else:
            resultado.descartados.append(evaluado)

    # Lo grande primero: es lo que mira cualquiera al abrir el mapa.
    resultado.viables.sort(key=lambda e: -e.candidato.capacidad_mw)
    resultado.marginales.sort(key=lambda e: -e.candidato.capacidad_mw)
    return resultado
