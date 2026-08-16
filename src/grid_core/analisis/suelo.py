"""Cuánto suelo queda libre de verdad alrededor de un punto de conexión.

Es el número que faltaba. Hasta ahora sabíamos si una capa tocaba o no; ahora sabemos
cuánta superficie deja, que es lo único que permite decir si cabe un proyecto.

La regla: **solo cuenta como comprobado lo que se ha podido consultar**. Si falta una capa
bloqueante por descargar, no se resta nada suyo y el resultado queda marcado como cota
superior — puede haber ese suelo o menos, nunca más. Dar un porcentaje sin decirlo sería
prometer suelo que quizá no existe, y en prefactibilidad eso se paga caro.
"""

from dataclasses import dataclass


@dataclass
class SueloDisponible:
    libre_ha: float
    porcentaje: float
    es_fiable: bool
    sin_comprobar: tuple[str, ...] = ()

    @property
    def es_cota_superior(self) -> bool:
        """Si falta alguna capa, el número es un máximo, no una medida."""
        return not self.es_fiable

    def cabe(self, necesarias_ha: float) -> bool | None:
        """¿Cabe un proyecto de ese tamaño? None si no se puede afirmar.

        Con datos incompletos se devuelve None a propósito. Un `True` ahí sería prometer
        suelo sin haberlo comprobado; un `False` descartaría un nudo que quizá vale.
        """
        if not self.es_fiable and self.libre_ha >= necesarias_ha:
            return None
        return self.libre_ha >= necesarias_ha

    def resumen(self) -> str:
        if self.es_fiable:
            return f"{self.libre_ha:.1f} ha libres ({self.porcentaje:.0f}% del entorno)"
        return (
            f"Hasta {self.libre_ha:.1f} ha libres, sin comprobar: "
            f"{', '.join(self.sin_comprobar)}. El dato es un máximo, no una medida."
        )


def evaluar_suelo(
    superficie_anillo_ha: float,
    afectada_ha: float,
    capas_comprobadas: tuple[str, ...],
    capas_exigidas: tuple[str, ...],
) -> SueloDisponible:
    """Suelo libre tras descontar lo afectado, sabiendo qué se ha podido mirar.

    `afectada_ha` debe venir ya unida geométricamente: si llega como suma de capas que se
    solapan, se contaría dos veces el mismo terreno.
    """
    libre = max(0.0, superficie_anillo_ha - afectada_ha)
    faltan = tuple(c for c in capas_exigidas if c not in capas_comprobadas)

    return SueloDisponible(
        libre_ha=libre,
        porcentaje=(libre / superficie_anillo_ha * 100) if superficie_anillo_ha else 0.0,
        es_fiable=not faltan,
        sin_comprobar=faltan,
    )
