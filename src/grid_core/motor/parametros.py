"""Todas las variables del motor, juntas y editables.

Es lo que permite que cada usuario filtre con SUS criterios: su CAPEX, su TIR mínima, sus
distancias máximas, su precio de suelo. El motor no cambia; cambian los parámetros.

Lo importante de este módulo no son los números, es que **recuerda cuáles ha tocado el
usuario**. Si alguien mete su propio CAPEX y le sale una TIR estupenda, el informe tiene
que poder decir que sale con sus supuestos y no con los nuestros. Sin esa trazabilidad, un
sistema así se convierte en una máquina de justificar lo que uno ya quería creer.
"""

from dataclasses import dataclass, field, fields, replace

from grid_core.analisis.criterio import Umbrales
from grid_core.analisis.tecnologias import TECNOLOGIAS
from grid_core.finanzas.degradacion import DEGRADACION


@dataclass(frozen=True)
class Parametros:
    """Los ajustables del motor para una tecnología."""

    tecnologia: str

    # Qué se evalúa: solo lo técnico o también lo económico.
    modo: str

    # Implantación
    ha_por_mw: float
    radio_max_m: int
    holgura_suelo: float

    # Económicos
    capex_eur_mw: float | None
    opex_eur_mw_anio: float | None
    precio_suelo_eur_ha: float | None
    tir_minima: float

    # Evacuación
    km_linea_max: float
    soterrada: bool

    # Financiación y tiempo
    prima_aval_anual: float | None
    anios_vida: int

    # Degradación de los equipos, que el usuario puede ajustar a la garantía que tenga.
    degradacion_anual: float

    # Qué capas se exigen. Por defecto las bloqueantes de la tecnología, pero un promotor
    # puede querer añadir condicionantes o quitar alguna que en su caso no aplique.
    capas_exigidas: tuple

    # Filtros de red: mirar solo cierta distribuidora o cierto nivel de tensión.
    distribuidoras: tuple
    tension_min_kv: float | None
    tension_max_kv: float | None

    # Qué campos ha cambiado el usuario respecto de los valores del sistema.
    modificados: frozenset = field(default_factory=frozenset)

    @classmethod
    def base(cls, tecnologia: str) -> "Parametros":
        """Los valores de partida del sistema, medidos o declarados en sus módulos.

        Los que van a None no tienen valor por defecto a propósito: son datos que dependen
        del proyecto o del proveedor, y ponerles un número de oficio sería inventarlo.
        """
        ficha = TECNOLOGIAS[tecnologia]
        umbrales = Umbrales()

        return cls(
            tecnologia=tecnologia,
            modo=umbrales.modo,
            ha_por_mw=ficha.ha_por_mw,
            radio_max_m=ficha.radio_max_m,
            holgura_suelo=umbrales.holgura_suelo,
            capex_eur_mw=None,
            opex_eur_mw_anio=None,
            precio_suelo_eur_ha=None,
            tir_minima=umbrales.tir_minima,
            km_linea_max=ficha.radio_max_m / 1000,
            soterrada=False,
            prima_aval_anual=None,
            anios_vida=25,
            degradacion_anual=DEGRADACION[tecnologia].tasa_anual,
            capas_exigidas=ficha.bloqueantes,
            distribuidoras=(),
            tension_min_kv=None,
            tension_max_kv=None,
        )

    def con(self, **cambios) -> "Parametros":
        """Una copia con lo que cambie el usuario, anotando qué tocó."""
        validos = {f.name for f in fields(self)} - {"modificados", "tecnologia"}
        desconocidos = set(cambios) - validos
        if desconocidos:
            raise ValueError(
                f"parámetro desconocido: {', '.join(sorted(desconocidos))}. "
                f"Los válidos son: {', '.join(sorted(validos))}"
            )

        return replace(self, **cambios, modificados=self.modificados | set(cambios))

    def aviso_de_supuestos(self) -> str:
        """La frase que separa nuestros supuestos de los del usuario."""
        if not self.modificados:
            return (
                "Calculado con los valores base del sistema. Ninguno ha sido modificado."
            )
        return (
            "Calculado con valores modificados por el usuario: "
            + ", ".join(sorted(self.modificados))
            + ". El resto son los valores base del sistema."
        )
