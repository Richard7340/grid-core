"""Curva de precio a futuro: lo que cotiza el mercado y lo que suponemos nosotros.

OMIP cotiza futuros anuales de electricidad española con bastantes años de horizonte. Eso
no es la previsión de nadie: es el precio al que hoy se compra y se vende energía de esos
años, con dinero de por medio. Anclar ahí los primeros años de un proyecto es lo más
defendible que se puede hacer, y es infinitamente mejor que una curva inventada.

Lo que va más allá del último año cotizado sí es hipótesis, y va marcado. Un proyecto de
25 años tendrá una parte de mercado y otra de supuesto, y quien lea el modelo tiene
derecho a saber dónde está la frontera.
"""

from dataclasses import dataclass, field


@dataclass
class PrecioAnual:
    anio: int
    eur_mwh: float
    # True mientras lo diga el mercado; False cuando lo digamos nosotros.
    es_cotizado: bool = True


@dataclass
class CurvaForward:
    fecha_cotizacion: str
    precios: list[PrecioAnual] = field(default_factory=list)

    @property
    def ultimo_anio_cotizado(self) -> int:
        cotizados = [p.anio for p in self.precios if p.es_cotizado]
        return max(cotizados) if cotizados else 0

    def precio(self, anio: int) -> PrecioAnual | None:
        for p in self.precios:
            if p.anio == anio:
                return p
        return None

    def procedencia(self) -> str:
        """De dónde sale cada tramo. Va en el informe, no en un pie de página."""
        cotizados = [p.anio for p in self.precios if p.es_cotizado]
        supuestos = [p.anio for p in self.precios if not p.es_cotizado]
        if not cotizados:
            return "Curva enteramente supuesta: ningún año está respaldado por mercado."

        texto = (
            f"De {min(cotizados)} a {max(cotizados)}, precio que cotiza el mercado de "
            f"futuros a fecha {self.fecha_cotizacion}."
        )
        if supuestos:
            texto += (
                f" De {min(supuestos)} a {max(supuestos)}, extrapolación propia a partir "
                f"del último año cotizado: es una hipótesis, no una previsión de mercado."
            )
        return texto


def completar_hasta(
    curva: CurvaForward, anio_final: int, crecimiento_anual: float = 0.0
) -> CurvaForward:
    """Alarga la curva hasta el año que haga falta, marcando lo añadido como supuesto.

    La extrapolación arranca del último precio que dijo el mercado, no de un nivel
    elegido: continuar desde donde el mercado calla es lo único que se puede justificar.
    """
    ultimo = curva.ultimo_anio_cotizado
    if anio_final <= ultimo:
        raise ValueError(
            f"la curva ya cotiza hasta {ultimo}: no hay nada que completar hasta {anio_final}"
        )

    base = curva.precio(ultimo).eur_mwh
    añadidos = [
        PrecioAnual(anio, base * (1 + crecimiento_anual) ** (anio - ultimo), es_cotizado=False)
        for anio in range(ultimo + 1, anio_final + 1)
    ]
    return CurvaForward(fecha_cotizacion=curva.fecha_cotizacion, precios=curva.precios + añadidos)


# ── Descarga desde OMIP ──────────────────────────────────────────────────────
import re  # noqa: E402

import httpx  # noqa: E402

URL_OMIP = "https://www.omip.pt/es/dados-mercado"
AGENTE = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-ES,es;q=0.9",
}


def leer_contratos_anuales(html: str, fecha: str) -> CurvaForward:
    """Los futuros anuales de electricidad española (contratos FTB YR).

    Cada fila lleva varias columnas y el precio de referencia es la última cifra antes
    del código ISIN. Se toma así porque las columnas de puja suelen venir vacías fuera
    del horario de negociación, y quedarse con la primera daría 'n.a.' casi siempre.
    """
    texto = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    precios = []

    for trozo in re.split(r"(?=FTB\s+YR-)", texto)[1:]:
        anio = re.match(r"FTB\s+YR-(\d{2})", trozo)
        if not anio:
            continue
        cifras = re.findall(r"\b(\d{1,3}\.\d{2})\b", trozo.split("ISIN")[0])
        if cifras:
            precios.append(PrecioAnual(2000 + int(anio.group(1)), float(cifras[-1])))

    return CurvaForward(fecha_cotizacion=fecha, precios=sorted(precios, key=lambda p: p.anio))


def descargar_forward(fecha: str, tiempo_maximo: float = 45.0) -> CurvaForward:
    """La curva anual que cotiza OMIP hoy. `fecha` es solo la etiqueta de cuándo se pidió."""
    with httpx.Client(timeout=tiempo_maximo, follow_redirects=True, headers=AGENTE, verify=False) as c:
        respuesta = c.get(URL_OMIP)
    if respuesta.status_code != 200:
        raise RuntimeError(f"OMIP respondió {respuesta.status_code}")
    return leer_contratos_anuales(respuesta.text, fecha)
