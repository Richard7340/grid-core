"""Decidir si una oportunidad merece la pena, como lo haría alguien con experiencia.

El orden importa y no es casual: primero lo que mata el proyecto (capacidad, suelo,
bloqueantes), que es barato de comprobar, y solo después lo caro. Es como filtra un
desarrollador, y es lo que evita gastar un modelo financiero en un nudo imposible.

La regla que gobierna todo esto: **cuando falta un dato, no se decide**. Un criterio que
ante la duda descarta pierde oportunidades buenas sin que nadie se entere; uno que ante
la duda acepta cuela proyectos inviables hasta que alguien se gasta el dinero. Los dos
son malos. Lo honesto es devolver "sin determinar" y decir qué falta.
"""

from dataclasses import dataclass, field

from grid_core.analisis.tecnologias import TECNOLOGIAS, superficie_necesaria_ha


MODOS = ("tecnico", "tecnico_economico")


@dataclass
class Umbrales:
    """Lo que hace que una oportunidad interese. Se ajusta por cliente y por momento."""

    tir_minima: float = 0.08
    # Margen sobre el suelo estrictamente necesario: nunca cabe justo.
    holgura_suelo: float = 1.3
    # Qué se evalúa. En modo técnico no se mira dinero: existe para que quien no tenga
    # datos económicos fiables pueda trabajar sin verse empujado a inventarlos.
    modo: str = "tecnico_economico"

    def __post_init__(self):
        if self.modo not in MODOS:
            raise ValueError(f"modo debe ser uno de {MODOS}")


@dataclass
class Veredicto:
    decision: str  # viable | viable_tecnicamente | marginal | descartada | sin_determinar
    motivos: list[str] = field(default_factory=list)

    @property
    def es_concluyente(self) -> bool:
        return self.decision != "sin_determinar"


def evaluar(
    tecnologia: str,
    potencia_mw: float,
    capacidad_nudo_mw: float,
    superficie_libre_ha: float,
    distancia_nudo_m: float,
    tir: float | None,
    bloqueantes_comprobados: bool,
    bloqueantes_encontrados: tuple[str, ...] = (),
    umbrales: Umbrales | None = None,
) -> Veredicto:
    """El veredicto sobre una oportunidad, siempre con su motivo."""
    umbrales = umbrales or Umbrales()
    ficha = TECNOLOGIAS[tecnologia]

    # 1. Lo que la mata, y es barato de mirar.
    if potencia_mw > capacidad_nudo_mw:
        return Veredicto("descartada", [
            f"La capacidad del nudo ({capacidad_nudo_mw:.0f} MW) no admite "
            f"{potencia_mw:.0f} MW"])

    if bloqueantes_encontrados:
        return Veredicto("descartada", [
            f"Afección bloqueante: {', '.join(bloqueantes_encontrados)}"])

    necesaria = superficie_necesaria_ha(tecnologia, potencia_mw) * umbrales.holgura_suelo
    if superficie_libre_ha < necesaria:
        return Veredicto("descartada", [
            f"Suelo insuficiente: hacen falta {necesaria:.1f} ha y hay "
            f"{superficie_libre_ha:.1f} ha libres"])

    if distancia_nudo_m > ficha.radio_max_m:
        return Veredicto("descartada", [
            f"El suelo está a {distancia_nudo_m/1000:.1f} km, más allá de los "
            f"{ficha.radio_max_m/1000:.0f} km que aguanta la evacuación de {ficha.nombre}"])

    # 2. Lo que impide decidir. Va DESPUÉS de los descartes: si el nudo no da capacidad,
    #    da igual que no se pudiera consultar Red Natura, el proyecto no existe igual.
    if not bloqueantes_comprobados:
        return Veredicto("sin_determinar", [
            "No se pudieron comprobar todas las capas bloqueantes: sin eso, un 'viable' "
            "sería una promesa sin respaldo"])

    # 3. Lo económico, solo sobre lo que ha sobrevivido, y solo si se pidió mirarlo.
    if umbrales.modo == "tecnico":
        return Veredicto("viable", [
            f"Cumple lo técnico: nudo con {capacidad_nudo_mw:.0f} MW, "
            f"{superficie_libre_ha:.1f} ha libres a {distancia_nudo_m/1000:.1f} km. "
            f"No se ha evaluado la rentabilidad"])

    if tir is None:
        return Veredicto("viable_tecnicamente", [
            "Cumple lo técnico. Falta el modelo financiero para saber si además "
            "interesa: sin TIR no hay decisión económica"])

    if tir < umbrales.tir_minima:
        return Veredicto("marginal", [
            f"Técnicamente posible, pero la TIR ({tir:.1%}) queda por debajo del "
            f"{umbrales.tir_minima:.0%} exigido. Puede cambiar con el precio de mercado "
            f"o con una oferta mejor"])

    return Veredicto("viable", [
        f"Nudo con {capacidad_nudo_mw:.0f} MW, {superficie_libre_ha:.1f} ha libres a "
        f"{distancia_nudo_m/1000:.1f} km y TIR del {tir:.1%}"])
