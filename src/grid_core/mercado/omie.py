"""Precios del mercado diario ibérico, publicados por OMIE.

El fichero `marginalpdbc_AAAAMMDD.1` es público y no pide credenciales. Trae el precio
marginal de casación por periodo, para España y para Portugal.

Dos cosas se comprobaron contra el propio OMIE antes de escribir esto, porque equivocarse
en cualquiera de las dos mete un error sistemático en todos los modelos financieros:

- **El día tiene 96 periodos, no 24.** El mercado ibérico casa en tramos de 15 minutos.
  Quien lea 24 valores estará leyendo las seis primeras horas y creyendo que es el día.
- **La quinta columna es Portugal y la sexta España.** Contrastado con las series
  etiquetadas del portal de OMIE en cuatro periodos del 14 de agosto de 2026, día en que
  los dos sistemas se desacoplaron y por tanto se pueden distinguir. Cuando el mercado
  está acoplado ambas columnas son idénticas y no hay forma de saber cuál es cuál.
"""

from dataclasses import dataclass
from datetime import date

import httpx

PERIODOS_DIA = 96
MINUTOS_POR_PERIODO = 15
AGENTE = {"User-Agent": "grid-core/0.1 (consulta de precios publicados del mercado)"}
URL = ("https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc"
       "&filename=marginalpdbc_{fecha:%Y%m%d}.1")


@dataclass
class PrecioMarginal:
    fecha: date
    periodo: int  # de 1 a 96
    portugal_eur_mwh: float
    espana_eur_mwh: float


def precio_de_periodo(periodo: int) -> str:
    """La hora en la que empieza un periodo. El 1 es 00:00 y el 96 las 23:45."""
    minutos = (periodo - 1) * MINUTOS_POR_PERIODO
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def leer_marginal(texto: str) -> list[PrecioMarginal]:
    """Lee el fichero, saltándose la cabecera y el asterisco de cierre."""
    precios = []
    for linea in texto.splitlines():
        campos = [c for c in linea.split(";") if c.strip()]
        if len(campos) < 6 or not campos[0].strip().isdigit():
            continue
        try:
            precios.append(PrecioMarginal(
                fecha=date(int(campos[0]), int(campos[1]), int(campos[2])),
                periodo=int(campos[3]),
                portugal_eur_mwh=float(campos[4]),
                espana_eur_mwh=float(campos[5]),
            ))
        except ValueError:
            continue
    return precios


def media_diaria(precios: list[PrecioMarginal]) -> float | None:
    """La media española del día. None si no hay datos: devolver 0 sería peor, porque
    entraría en un modelo financiero como si fuera un precio."""
    if not precios:
        return None
    return sum(p.espana_eur_mwh for p in precios) / len(precios)


def descargar_dia(dia: date, tiempo_maximo: float = 45.0) -> list[PrecioMarginal]:
    """Los precios de una sesión. Lanza si OMIE no la publica (fines de semana sí hay)."""
    with httpx.Client(timeout=tiempo_maximo, follow_redirects=True, headers=AGENTE, verify=False) as c:
        respuesta = c.get(URL.format(fecha=dia))
    if respuesta.status_code != 200:
        raise RuntimeError(f"OMIE respondió {respuesta.status_code} para {dia}")
    return leer_marginal(respuesta.text)
