"""Datos de servicios de ajuste desde la API pública de REE, sin token.

ESIOS exige un token personal para servir datos, pero REE mantiene además una API abierta
en `apidatos.ree.es` que no lo pide. No da lo mismo, y conviene tener clara la diferencia
antes de construir nada encima:

- **Lo que SÍ da**: el coste total de los servicios de ajuste y la energía gestionada, con
  granularidad MENSUAL. Sirve para dimensionar la bolsa y ver su evolución. En 2025 fueron
  3.855 millones de euros.
- **Lo que NO da**: el precio por hora y por servicio. Sin eso no se puede calcular lo que
  cobraría un activo concreto, porque un BESS no captura la media: captura las horas caras.

Es decir: esta vía sirve para saber **cuánto dinero hay en juego**, no para modelar el
ingreso de un proyecto. Para lo segundo hace falta el token de ESIOS, que es gratuito y se
pide por correo a consultasios@ree.es.

Lo digo aquí porque es el error fácil: cargar estos datos, ver que hay miles de millones y
creer que ya se puede modelar un BESS. No se puede.
"""

import json
import urllib.request
from dataclasses import dataclass
from datetime import date

BASE = "https://apidatos.ree.es/es/datos"

# Los widgets que responden sin token. Comprobados uno a uno: el resto devuelve error o
# viene vacío para estas fechas.
WIDGETS = {
    "coste_servicios_ajuste": "mercados/coste-servicios-ajuste",
    "energia_gestionada": "mercados/energia-gestionada-servicios-ajuste",
    "balance_electrico": "balance/balance-electrico",
}

# La granularidad horaria y diaria devuelve «datos no disponibles» en estos widgets: solo
# la mensual responde. No es un límite nuestro, es lo que publica la API.
GRANULARIDAD = "month"

AVISO = (
    "Datos MENSUALES de la API pública de REE. Sirven para dimensionar el mercado, NO para "
    "modelar el ingreso de un activo concreto: un almacenamiento no captura la media "
    "mensual, captura las horas caras. Para el precio horario por servicio hace falta el "
    "token de ESIOS (gratuito, consultasios@ree.es)."
)


@dataclass
class Serie:
    titulo: str
    valores: list[tuple[str, float]]
    unidad: str = ""
    aviso: str = AVISO

    @property
    def total(self) -> float:
        return sum(v for _, v in self.valores)

    @property
    def media(self) -> float | None:
        return self.total / len(self.valores) if self.valores else None


def _pedir(widget: str, desde: date, hasta: date) -> dict:
    url = (
        f"{BASE}/{widget}?start_date={desde:%Y-%m-%d}T00:00"
        f"&end_date={hasta:%Y-%m-%d}T23:59&time_trunc={GRANULARIDAD}"
    )
    peticion = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(peticion, timeout=40) as respuesta:
        return json.loads(respuesta.read())


def series_de(clave: str, desde: date, hasta: date) -> list[Serie]:
    """Las series de un widget, o lista vacía si la API no tiene datos para ese rango.

    Devuelve vacío en vez de reventar porque la API responde con un error legible cuando
    no hay dato, y eso no es un fallo: es información de que ahí no hay nada.
    """
    if clave not in WIDGETS:
        raise KeyError(f"widget desconocido: '{clave}'. Disponibles: {', '.join(WIDGETS)}")

    datos = _pedir(WIDGETS[clave], desde, hasta)
    if "errors" in datos:
        return []

    salida = []
    for serie in datos.get("included", []):
        atributos = serie.get("attributes", {})
        valores = [
            (v["datetime"][:7], float(v["value"]))
            for v in atributos.get("values", [])
            if v.get("value") is not None
        ]
        if valores:
            salida.append(
                Serie(
                    titulo=atributos.get("title", ""),
                    valores=valores,
                    unidad=atributos.get("magnitude") or "",
                )
            )
    return salida


def coste_de_los_ajustes(desde: date, hasta: date) -> Serie | None:
    """Lo que cuesta al sistema el conjunto de los servicios de ajuste.

    Es el tamaño de la bolsa: en 2025, 3.855 millones de euros. Un BESS compite por una
    parte de eso, pero cuánto le toca depende de dónde esté y de qué servicios pueda
    prestar, no de este número.
    """
    series = series_de("coste_servicios_ajuste", desde, hasta)
    return series[0] if series else None
