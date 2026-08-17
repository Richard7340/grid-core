"""El camino administrativo completo: hitos, entregables y plazos.

Lo que un promotor necesita saber antes de gastar un euro: por dónde tiene que pasar, en
qué orden, qué papel lleva a cada sitio y cuánto va a esperar. Hoy eso se paga; aquí es
lo que la plataforma enseña gratis.

**Lo legal y lo real no se mezclan nunca.** El plazo legal es lo que la ley obliga a la
administración: sirve para saber qué se puede exigir y cuándo opera el silencio. El plazo
real es lo que tardó de verdad, medido sobre proyectos publicados en boletines. En
Extremadura hay expedientes con 32 meses reales donde la ficha oficial dice 3. Enseñar
solo el legal es engañar al que planifica; enseñar solo el real es quitarle el argumento
para reclamar. Se enseñan los dos, separados y con su procedencia.

Y el total nunca se presenta como si lo dijera una norma: ninguna ley fija el plazo de
punta a punta. Es una suma nuestra de máximos legales consecutivos, y se dice.
"""

from dataclasses import dataclass, field

AVISO_TOTAL = (
    "El total es la SUMA de los plazos máximos de cada fase, no una cifra que fije "
    "ninguna norma. Las fases pueden solaparse o encadenarse con esperas intermedias."
)


@dataclass(frozen=True)
class Entregable:
    """Un documento que hay que presentar en un hito."""

    nombre: str
    descripcion: str
    obligatorio: bool = True
    norma: str = ""  # el artículo que lo exige, si es específico de este entregable


@dataclass
class Hito:
    """Una parada del procedimiento, con lo que la ley da de plazo y lo que se tardó."""

    comunidad: str
    nombre: str
    orden: int
    norma: str
    articulo: str
    plazo_legal_meses: int | None = None
    silencio: str = ""
    entregables: tuple[Entregable, ...] = ()
    # A qué tecnologías pertenece este hito. Vacío = lo recorre cualquiera.
    # Sirve para separar caminos ALTERNATIVOS: en Aragón la eólica va por un procedimiento
    # conjunto de 6 meses y la no eólica por dos de 3. Sumarlos daría un plazo de nadie.
    # Se listan las tecnologías una a una: la ley aragonesa dice "no eólica", pero una
    # exclusión guardada como negación se vuelve ambigua en cuanto aparece una tecnología
    # nueva que nadie tenía en la cabeza al escribirla.
    aplica_a: tuple[str, ...] = ()
    # Trámites que transcurren DENTRO del plazo de otro hito, no después. La Comunitat
    # Valenciana da 10 meses para resolver, y la información pública y los informes corren
    # dentro de ese plazo: sumarlos daría 13 meses donde la ley da 10.
    dentro_de: str | None = None
    # Lo contrario: un trámite que PARA el reloj del otro. La evaluación ambiental
    # valenciana suspende los 10 meses, así que su duración sí se añade al total.
    suspende: str | None = None
    # Se rellenan al cruzar con lo medido en boletines; nacen vacíos a propósito.
    plazo_real_meses: float | None = None
    plazo_real_casos: int = 0
    plazo_real_fiable: bool = False

    def __post_init__(self):
        if not self.norma or not self.articulo:
            raise ValueError(
                f"el hito '{self.nombre}' de {self.comunidad} no dice de qué norma y "
                f"artículo sale: un plazo sin fundamento no se puede reclamar"
            )


@dataclass
class Ruta:
    comunidad: str
    hitos: list[Hito] = field(default_factory=list)
    aviso_del_total: str = AVISO_TOTAL
    tecnologia: str | None = None

    @property
    def hay_caminos_alternativos(self) -> bool:
        """¿Quedan en la ruta hitos de tecnologías distintas, que se excluyen entre sí?"""
        propias = {h.aplica_a for h in self.hitos if h.aplica_a}
        return len(propias) > 1

    @property
    def plazo_legal_meses(self) -> int | None:
        """Suma de los máximos legales de UN camino.

        Devuelve None si la ruta mezcla caminos alternativos: sumar el procedimiento
        eólico y el solar daría una cifra que no le corresponde a ningún proyecto. Para
        obtener el total hay que decir la tecnología.
        """
        if not self.hitos or self.hay_caminos_alternativos:
            return None
        plazos = [
            h.plazo_legal_meses
            for h in self.hitos
            if h.plazo_legal_meses is not None and h.dentro_de is None
        ]
        return sum(plazos) if plazos else None

    def hitos_internos_de(self, nombre: str) -> list[str]:
        """Qué trámites transcurren dentro del plazo de este hito.

        Siguen apareciendo en la ruta aunque no sumen: el promotor tiene que saber que
        existen y qué entrega en cada uno.
        """
        return [h.nombre for h in self.hitos if h.dentro_de == nombre]

    @property
    def plazo_real_meses(self) -> float | None:
        """Suma SOLO de lo medido. Nunca se completa con plazos legales.

        Mezclar un tramo real con dos legales daría un número que no es ni lo que la ley
        promete ni lo que la realidad enseña. Lo que falta por medir se dice aparte.
        """
        medidos = [h.plazo_real_meses for h in self.hitos if h.plazo_real_meses is not None]
        return sum(medidos) if medidos else None

    @property
    def hitos_sin_medir(self) -> list[str]:
        """Qué tramos del total real siguen sin un solo caso detrás."""
        return [h.nombre for h in self.hitos if h.plazo_real_meses is None]


def ruta_de(
    comunidad: str,
    hitos: list[Hito],
    medidos: dict[str, dict] | None = None,
    tecnologia: str | None = None,
) -> Ruta:
    """Monta la ruta de una comunidad, ordenada por el procedimiento y con lo medido.

    Si se dice la tecnología, se queda solo con el camino que le toca a ese proyecto y
    con los hitos comunes. Sin ella se devuelven todos los caminos, marcados como
    alternativos y sin total: un promotor concreto recorre uno, no la suma.

    `medidos` viene de `registro.plazo_medido()`: mediana, número de casos y si son
    suficientes para llamarlo estadística.
    """
    propios = sorted(
        (
            h for h in hitos
            if h.comunidad == comunidad
            and (tecnologia is None or not h.aplica_a or tecnologia in h.aplica_a)
        ),
        key=lambda h: h.orden,
    )

    for hito in propios:
        medida = (medidos or {}).get(hito.nombre)
        if not medida:
            continue
        hito.plazo_real_meses = medida.get("mediana_meses")
        hito.plazo_real_casos = medida.get("casos", 0)
        hito.plazo_real_fiable = medida.get("fiable", False)

    return Ruta(comunidad=comunidad, hitos=propios, tecnologia=tecnologia)
