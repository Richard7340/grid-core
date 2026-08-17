"""Cómo se mueve la capacidad de un nudo: a saltos, no en pendiente.

La foto de hoy dice cuánta capacidad queda. No dice lo que de verdad necesita saber quien
va a invertir: si esos 80 MW llevan dos años ahí o si hace tres meses había 300.

**Este módulo se escribió primero midiendo una pendiente mensual, y estaba mal.** Al
pasarlo por los 5.739 nudos reales no apareció NI UNO con tendencia lineal limpia: 1.625
nunca se mueven, 675 se mueven de forma errática y 228 a escalones. La capacidad no se
llena poco a poco; entra un proyecto de golpe, o sale. Una fecha de agotamiento
extrapolada de "MW por mes" habría sido una cifra que ningún nudo iba a cumplir.

Lo que sí describe esa realidad es el TAMAÑO DE LOS SALTOS. Si quedan 80 MW y los
movimientos típicos son de 40, caben dos proyectos: eso es una carrera. Si son de 2 MW,
hay margen. Esa es la pregunta que de verdad se hace quien va a invertir, y se puede
contestar sin extrapolar nada.

Como en `evolucion`, se mide el cuánto y se calla el porqué: saber si un movimiento fue un
permiso caducado o un proyecto nuevo exige cruzarlo con el boletín.
"""

import statistics
from dataclasses import dataclass

FOTOS_MINIMAS = 3

# Un nudo donde caben pocos movimientos típicos está en disputa: cada mes que pasa sin
# solicitar es un competidor que puede haberse llevado el hueco.
MOVIMIENTOS_PARA_NO_ESTAR_DISPUTADO = 4.0

# Por debajo de esto un cambio es ruido de redondeo del gestor, no un movimiento real.
CAMBIO_MINIMO_MW = 0.1

AVISO = (
    "El movimiento medido NO dice su causa: un salto puede ser un permiso caducado, un "
    "proyecto nuevo, una ampliación de red o un recálculo del gestor. Para saberlo hay "
    "que cruzarlo con el boletín oficial de la comunidad."
)


@dataclass
class Movimiento:
    nudo: str | None
    perfil: str  # quieto | ocupandose | liberandose | ida_y_vuelta | sin_datos
    fotos: int
    saltos: int
    disponible_actual_mw: float
    salto_tipico_mw: float | None = None
    salto_mayor_mw: float | None = None
    movimientos_que_caben: float | None = None
    aviso: str = AVISO
    causa: str | None = None

    @property
    def disputado(self) -> bool:
        """¿Queda sitio para pocos proyectos más de los que suelen entrar aquí?"""
        if self.movimientos_que_caben is None:
            return False
        return self.movimientos_que_caben < MOVIMIENTOS_PARA_NO_ESTAR_DISPUTADO


def _perfil(diferencias: list[float]) -> str:
    """Hacia dónde se mueve el nudo, mirando el sentido de sus saltos."""
    bajadas = sum(1 for d in diferencias if d < 0)
    subidas = sum(1 for d in diferencias if d > 0)

    if bajadas and subidas:
        return "ida_y_vuelta"
    if bajadas:
        return "ocupandose"
    return "liberandose"


def movimiento_de_nudo(
    serie: list[tuple[str, float]], nudo: str | None = None
) -> Movimiento:
    """Caracteriza un nudo por sus saltos, a partir de las fotos mensuales guardadas."""
    ordenada = sorted(serie)
    valores = [v for _, v in ordenada]
    actual = valores[-1] if valores else 0.0

    if len(valores) < FOTOS_MINIMAS:
        return Movimiento(
            nudo=nudo,
            perfil="sin_datos",
            fotos=len(valores),
            saltos=0,
            disponible_actual_mw=actual,
        )

    diferencias = [
        b - a for a, b in zip(valores, valores[1:]) if abs(b - a) >= CAMBIO_MINIMO_MW
    ]

    if not diferencias:
        return Movimiento(
            nudo=nudo,
            perfil="quieto",
            fotos=len(valores),
            saltos=0,
            disponible_actual_mw=actual,
        )

    tamanos = [abs(d) for d in diferencias]
    tipico = statistics.median(tamanos)

    # Cuántos movimientos como los de aquí caben en lo que queda. Es una cuenta, no una
    # predicción: no dice cuándo pasará, dice cuánto margen hay.
    caben = round(actual / tipico, 1) if tipico > 0 else None

    return Movimiento(
        nudo=nudo,
        perfil=_perfil(diferencias),
        fotos=len(valores),
        saltos=len(diferencias),
        disponible_actual_mw=actual,
        salto_tipico_mw=round(tipico, 2),
        salto_mayor_mw=round(max(tamanos), 2),
        movimientos_que_caben=caben,
    )
