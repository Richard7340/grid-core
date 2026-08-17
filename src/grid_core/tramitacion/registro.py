"""Proyectos publicados en boletines autonómicos, y lo que se puede medir con ellos.

Cada comunidad publica sus proyectos cuando alcanzan una fase, pero nadie los junta.
Reunidos contestan preguntas que hoy solo se responden por intuición: cuánto tarda de
verdad una fotovoltaica en Aragón, si una comunidad ya va saturada, cuál resuelve antes.

Y le sirven al motor: un nudo en una comunidad con cien proyectos en cola no es la misma
oportunidad que uno donde no hay nadie esperando.

El cuidado principal de este módulo es no confundir un dato con una anécdota. Un plazo
medido sobre cuatro proyectos no puede presentarse igual que uno medido sobre doscientos.
"""

import statistics
from dataclasses import dataclass
from datetime import date

# Por debajo de esto, una mediana es una curiosidad, no una estadística.
MINIMO_PARA_ESTADISTICA = 10

FASES = (
    "informacion_publica", "autorizacion_previa", "declaracion_impacto",
    "autorizacion_construccion", "puesta_en_servicio",
)


@dataclass
class ProyectoPublicado:
    comunidad: str
    denominacion: str
    fase: str
    fecha_publicacion: str
    boletin: str
    referencia: str = ""
    tecnologia: str | None = None
    potencia_mw: float | None = None
    provincia: str | None = None
    municipio: str | None = None
    promotor: str | None = None
    nudo_declarado: str | None = None
    url: str = ""

    def __post_init__(self):
        if not self.boletin:
            raise ValueError(
                "un proyecto necesita saber de qué boletín sale: sin eso no se puede "
                "verificar ni volver a consultar"
            )


def concentracion_por_tecnologia(
    proyectos: list[ProyectoPublicado], comunidad: str
) -> dict[str, dict]:
    """Cuántos proyectos y cuántos MW hay de cada tecnología en una comunidad.

    Se cuentan las dos cosas porque no son lo mismo: diez proyectos de 5 MW no saturan
    una red como dos de 200.
    """
    resumen: dict[str, dict] = {}
    for p in proyectos:
        if p.comunidad != comunidad or not p.tecnologia:
            continue
        ficha = resumen.setdefault(p.tecnologia, {"proyectos": 0, "potencia_mw": 0.0})
        ficha["proyectos"] += 1
        ficha["potencia_mw"] += p.potencia_mw or 0.0
    return resumen


def plazo_medido(parejas: list[tuple[str, str]]) -> dict:
    """Cuánto se tarda de verdad entre dos fases, a partir de casos reales.

    Se devuelve la MEDIANA además de la media: un proyecto atascado ocho años dispara la
    media y no representa a nadie. Y se dice si hay casos suficientes, porque un plazo
    sacado de cuatro proyectos es una anécdota con pinta de dato.
    """
    meses = []
    for inicio, fin in parejas:
        a, b = date.fromisoformat(inicio), date.fromisoformat(fin)
        meses.append((b.year - a.year) * 12 + (b.month - a.month))

    if not meses:
        return {"casos": 0, "mediana_meses": None, "media_meses": None, "fiable": False}

    return {
        "casos": len(meses),
        "mediana_meses": statistics.median(meses),
        "media_meses": statistics.mean(meses),
        "fiable": len(meses) >= MINIMO_PARA_ESTADISTICA,
    }
