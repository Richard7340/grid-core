"""Qué régimen le toca a un proyecto según lo que es: tecnología, potencia y superficie.

Ésta es la pieza que convierte diecisiete legislaciones en una respuesta útil. Un promotor
no pregunta "¿qué dice el Anexo I del DLeg 1/2015?"; pregunta "tengo 12 MW de solar en
Soria, ¿qué me piden?". Entre una cosa y otra hay un conjunto de umbrales escritos en
normas distintas, y aquí se aplican de forma uniforme.

Dos decisiones de diseño, las dos por el mismo motivo:

- **Cada regla arrastra su norma y su artículo.** Una consecuencia sin fundamento no se
  puede comprobar ni discutir, y quien planifica con ella lo hace a ciegas. El constructor
  lo exige: no se puede crear una regla sin decir de dónde sale.
- **Faltar un dato no es lo mismo que no aplicar.** Si no sabemos las hectáreas, la regla
  de superficie no se dispara, pero tampoco se afirma que el proyecto queda libre: se dice
  qué falta. Un "sin afección" por ignorancia es peor que un "no lo sé".
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Regla:
    """Un umbral legal: qué le pasa a un proyecto que cae dentro de estos límites.

    Los límites que se dejan en None no filtran. Una regla sin tecnología alcanza a
    todas; una sin techo de potencia no tiene techo.
    """

    comunidad: str
    consecuencia: str
    norma: str
    articulo: str
    tecnologia: str | None = None
    potencia_min_mw: float | None = None
    potencia_max_mw: float | None = None
    superficie_min_ha: float | None = None
    superficie_max_ha: float | None = None

    def __post_init__(self):
        if not self.norma or not self.articulo:
            raise ValueError(
                f"la regla '{self.consecuencia}' de {self.comunidad} no dice de qué norma "
                f"y artículo sale: sin fundamento no entra en el sistema"
            )

    @property
    def mira_la_potencia(self) -> bool:
        return self.potencia_min_mw is not None or self.potencia_max_mw is not None

    @property
    def mira_la_superficie(self) -> bool:
        return self.superficie_min_ha is not None or self.superficie_max_ha is not None


@dataclass
class Proyecto:
    """Lo que sabemos del proyecto que se quiere clasificar."""

    comunidad: str
    tecnologia: str
    potencia_mw: float | None = None
    superficie_ha: float | None = None


@dataclass
class Clasificacion:
    consecuencias: set[str] = field(default_factory=set)
    fundamentos: list[Regla] = field(default_factory=list)
    datos_que_faltan: list[str] = field(default_factory=list)

    def fundamento_de(self, consecuencia: str) -> Regla | None:
        """La regla que impuso una consecuencia, para poder citarla en el informe."""
        for regla in self.fundamentos:
            if regla.consecuencia == consecuencia:
                return regla
        return None


def _dentro(valor: float, minimo: float | None, maximo: float | None) -> bool:
    """El mínimo incluye su propio valor; el máximo no.

    'Igual o superior a 10 MW' incluye el 10 exacto, y 'más de 100 ha' empieza en el 100.
    Los tramos así encajan sin solaparse: 10-100 ha y 100 ha en adelante no se pisan.
    """
    if minimo is not None and valor < minimo:
        return False
    if maximo is not None and valor >= maximo:
        return False
    return True


def clasificar(proyecto: Proyecto, reglas: list[Regla]) -> Clasificacion:
    """Aplica al proyecto todas las reglas de su comunidad.

    Un proyecto puede disparar varias consecuencias a la vez (entrar en el procedimiento
    autonómico Y necesitar evaluación ambiental): son cosas distintas y se acumulan.
    """
    resultado = Clasificacion()
    faltan: set[str] = set()

    for regla in reglas:
        if regla.comunidad != proyecto.comunidad:
            continue
        if regla.tecnologia is not None and regla.tecnologia != proyecto.tecnologia:
            continue

        if regla.mira_la_potencia:
            if proyecto.potencia_mw is None:
                faltan.add("potencia_mw")
                continue
            if not _dentro(proyecto.potencia_mw, regla.potencia_min_mw, regla.potencia_max_mw):
                continue

        if regla.mira_la_superficie:
            if proyecto.superficie_ha is None:
                faltan.add("superficie_ha")
                continue
            if not _dentro(
                proyecto.superficie_ha, regla.superficie_min_ha, regla.superficie_max_ha
            ):
                continue

        resultado.consecuencias.add(regla.consecuencia)
        resultado.fundamentos.append(regla)

    resultado.datos_que_faltan = sorted(faltan)
    return resultado
