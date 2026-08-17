"""La película de la capacidad: qué se libera y qué se ocupa, mes a mes.

Los gestores de red publican la foto de hoy y la sustituyen por la del mes siguiente. Al
guardarlas todas, la diferencia entre dos fotos consecutivas aparece sola, y es
información que no publica nadie: dónde se está soltando capacidad y dónde se está
agotando, antes de que se note.

**Una diferencia dice CUÁNTO, nunca POR QUÉ.** Cincuenta megavatios que aparecen pueden
ser un permiso caducado, una ampliación de la red o un recálculo del gestor. Este módulo
mide y deja la causa en blanco. Atribuirla sin cruzarla con un boletín o con una
resolución sería inventar, y quien lea el dato tomaría decisiones con una historia que
nos habríamos contado nosotros.

Dos cuidados más, los dos por no fabricar señales donde no las hay:

- **La primera vez que vemos un nudo no es una liberación.** Que empecemos a mirarlo no
  significa que acabe de soltar capacidad.
- **Un hueco en la serie no se atribuye a un solo mes.** Si falta abril, el salto de
  marzo a mayo se marca como de dos meses y deja de llamarse mes a mes.
"""

from dataclasses import dataclass, field

AVISO_CAUSA = (
    "Un cambio de capacidad NO dice su causa: puede ser un permiso caducado, una "
    "ampliación de red o un recálculo del gestor. Para saberlo hay que cruzarlo con el "
    "boletín o con la resolución correspondiente."
)


@dataclass(frozen=True)
class Foto:
    """La capacidad publicada de un nudo en un periodo."""

    nudo: str
    periodo: str  # AAAA-MM
    disponible_mw: float
    ccaa: str | None = None


@dataclass
class Cambio:
    nudo: str
    periodo: str
    periodo_anterior: str
    delta_mw: float
    disponible_antes_mw: float
    disponible_ahora_mw: float
    meses_transcurridos: int
    ccaa: str | None = None
    # Se deja explícitamente vacía: la causa no se deduce de la diferencia.
    causa: str | None = None
    aviso_de_causa: str = AVISO_CAUSA

    @property
    def sentido(self) -> str:
        return "liberada" if self.delta_mw > 0 else "ocupada"

    @property
    def es_mes_a_mes(self) -> bool:
        """Falso cuando falta algún mes por medio: el salto abarca más de un periodo."""
        return self.meses_transcurridos == 1


def _distancia_en_meses(anterior: str, actual: str) -> int:
    a_ano, a_mes = (int(p) for p in anterior.split("-"))
    b_ano, b_mes = (int(p) for p in actual.split("-"))
    return (b_ano - a_ano) * 12 + (b_mes - a_mes)


def evolucion_de_nudo(fotos: list[Foto]) -> list[Cambio]:
    """Compara fotos consecutivas de un mismo nudo y devuelve solo lo que se movió."""
    ordenadas = sorted(fotos, key=lambda f: f.periodo)
    cambios: list[Cambio] = []

    for anterior, actual in zip(ordenadas, ordenadas[1:]):
        delta = actual.disponible_mw - anterior.disponible_mw
        if delta == 0:
            continue
        cambios.append(
            Cambio(
                nudo=actual.nudo,
                periodo=actual.periodo,
                periodo_anterior=anterior.periodo,
                delta_mw=delta,
                disponible_antes_mw=anterior.disponible_mw,
                disponible_ahora_mw=actual.disponible_mw,
                meses_transcurridos=_distancia_en_meses(anterior.periodo, actual.periodo),
                ccaa=actual.ccaa,
            )
        )
    return cambios


def evolucion(fotos: list[Foto]) -> list[Cambio]:
    """Lo mismo, para un conjunto de nudos mezclados."""
    por_nudo: dict[str, list[Foto]] = {}
    for foto in fotos:
        por_nudo.setdefault(foto.nudo, []).append(foto)

    cambios = [c for serie in por_nudo.values() for c in evolucion_de_nudo(serie)]
    return sorted(cambios, key=lambda c: (c.periodo, c.nudo))


def resumen_por_comunidad(fotos: list[Foto]) -> dict[tuple[str, str], dict]:
    """Cuánto se liberó y cuánto se ocupó en cada comunidad, cada mes.

    Lo liberado y lo ocupado se cuentan por separado y NO se compensan antes de tiempo:
    un neto de cero puede esconder cincuenta megavatios que se soltaron y otros cincuenta
    que se cogieron, y eso no es lo mismo que un mes sin movimiento.
    """
    resumen: dict[tuple[str, str], dict] = {}

    for cambio in evolucion(fotos):
        if cambio.ccaa is None:
            continue
        clave = (cambio.ccaa, cambio.periodo)
        ficha = resumen.setdefault(
            clave,
            {"liberada_mw": 0.0, "ocupada_mw": 0.0, "nudos_con_cambio": 0, "nudos": set()},
        )
        if cambio.delta_mw > 0:
            ficha["liberada_mw"] += cambio.delta_mw
        else:
            ficha["ocupada_mw"] += -cambio.delta_mw
        ficha["nudos"].add(cambio.nudo)

    for ficha in resumen.values():
        ficha["nudos_con_cambio"] = len(ficha.pop("nudos"))
        ficha["neto_mw"] = ficha["liberada_mw"] - ficha["ocupada_mw"]

    return resumen
