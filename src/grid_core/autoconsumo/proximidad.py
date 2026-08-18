"""Qué consumos puede enganchar una instalación, y bajo qué régimen queda.

Este es el terreno donde más desinformación circula, así que conviene empezar por lo que
NO es verdad: el radio de proximidad ya no son 2.000 metros. Cambió seis veces desde 2019 y
una de ellas fue una reversión, que es lo que confunde a todo el mundo. El RDL 7/2025 lo
subió a 5.000 m en junio de 2025, el Congreso derogó ese decreto en julio y el radio volvió
a 2.000. En marzo de 2026 el RDL 7/2026 volvió a subirlo a 5.000, y este sí fue convalidado.
Cualquier nota escrita entre julio de 2025 y marzo de 2026 tiene el dato mal.

Y hay dos cosas que se pasan por alto casi siempre:

- **El criterio que más alcance da no es la distancia.** Compartir centro de transformación
  no tiene límite de metros ni de potencia. En un pueblo, o en un polígono con un CT común,
  llega más lejos que cualquier radio. Lo que hace falta para explotarlo no es geometría:
  es saber qué CUPS cuelga de qué centro de transformación.

- **El régimen económico lo decide la potencia, no la distancia.** El corte está en 100 kW:
  por debajo hay compensación simplificada y no hay que depositar aval. Por encima, no.
"""

import json
from dataclasses import dataclass
from pathlib import Path

FICHERO = Path(__file__).resolve().parents[3] / "config" / "autoconsumo.json"


@dataclass
class Criterio:
    """Una de las formas de que una instalación se considere próxima a un consumo."""

    clave: str
    titulo: str
    distancia_max_m: int | None
    potencia_max_mw: float | None
    tecnologias: list
    tipo: str
    norma: str
    articulo: str
    vigente_desde: str
    nota: str

    def aplica_a(self, potencia_mw: float, tecnologia: str) -> bool:
        """¿Sirve este criterio para un proyecto así?

        Una lista de tecnologías vacía significa que el precepto no distingue, no que no
        valga para ninguna: los 500 m y el centro de transformación valen para todo.
        """
        if self.potencia_max_mw is not None and potencia_mw > self.potencia_max_mw:
            return False
        if self.tecnologias and tecnologia not in self.tecnologias:
            return False
        return True


@dataclass
class Regimen:
    """Lo que le toca a una instalación por su potencia, no por dónde esté."""

    clave: str
    potencia_max_kw: float | None
    compensacion_simplificada: bool
    garantia_40_eur_kw: bool
    autorizacion_administrativa: bool
    inscripcion_raipree: bool
    norma: str
    nota: str


def _catalogo() -> dict:
    return json.loads(FICHERO.read_text(encoding="utf-8"))


def criterios() -> list:
    return [Criterio(**c) for c in _catalogo()["criterios_de_proximidad"]]


def criterio(clave: str) -> Criterio:
    for c in criterios():
        if c.clave == clave:
            return c
    raise KeyError(f"criterio de proximidad desconocido: '{clave}'")


def criterios_aplicables(potencia_mw: float, tecnologia: str = "FV") -> list:
    """Por qué vías puede este proyecto considerarse próximo a un consumo."""
    if potencia_mw <= 0:
        raise ValueError(
            f"potencia imposible: {potencia_mw} MW. Devolver criterios ante un dato roto "
            f"haría creer que hay una vía donde no la hay."
        )
    return [c.clave for c in criterios() if c.aplica_a(potencia_mw, tecnologia)]


def distancia_maxima_util(potencia_mw: float, tecnologia: str = "FV") -> int | None:
    """El radio que puede trazar el buscador para este proyecto.

    Devuelve None si los únicos criterios que le sirven no son de distancia: el centro de
    transformación y la referencia catastral no se resuelven con un buffer, se resuelven
    con un cruce de datos.
    """
    distancias = [
        c.distancia_max_m
        for c in criterios()
        if c.aplica_a(potencia_mw, tecnologia) and c.distancia_max_m is not None
    ]
    return max(distancias) if distancias else None


def regimen_por_potencia(potencia_kw: float) -> Regimen:
    """El régimen económico y de tramitación que le toca.

    El umbral legal dice «no superior a 100 kW», así que el 100 exacto entra en el régimen
    bueno. Ese detalle decide si hay que depositar aval o no.
    """
    if potencia_kw <= 0:
        raise ValueError(f"potencia imposible: {potencia_kw} kW")

    for r in _catalogo()["regimenes_por_potencia"]:
        techo = r["potencia_max_kw"]
        if techo is None or potencia_kw <= techo:
            return Regimen(**r)
    raise RuntimeError("catálogo de regímenes incompleto: falta el tramo sin techo")


def ventana_de_concurso() -> dict:
    """El 10% de capacidad reservada a concurso que se puede pedir por orden de llegada.

    Es capacidad hoy bloqueada esperando un concurso, liberada para renovables asociadas a
    autoconsumo. Dura dos años: sin la fecha de caducidad el dato se vuelve una promesa.
    """
    return _catalogo()["ventana_de_concurso"]


def exenciones() -> list:
    return _catalogo()["exenciones"]


def lo_que_se_cuenta_mal() -> list:
    """Los bulos frecuentes, con la norma que los desmiente.

    Se guardan porque un promotor llega con ellos aprendidos, y hace falta poder señalar
    el artículo en vez de discutir.
    """
    return _catalogo()["lo_que_el_mercado_cuenta_mal"]


def sin_verificar() -> list:
    """Lo que no se pudo confirmar en fuente oficial. Va en el módulo, no en una nota."""
    return _catalogo()["sin_verificar"]
