"""Recorre el boletín de Castilla y León y guarda los proyectos que publica.

El BOCYL publica cada día un sumario con el título completo de cada anuncio, y ese título
ya trae casi todo lo que necesitamos: la fase, el nombre del proyecto, el municipio y a
menudo el promotor y la potencia. No hace falta abrir cada disposición.

Es un servicio público: se pide un día cada vez y se espera entre peticiones. La misma
regla que con OMIE.

**Idempotente a propósito.** La referencia de cada registro es una huella del propio
texto, así que volver a pasar por un día ya cargado no duplica nada. Sin eso, un cron
mensual iría inflando el recuento de proyectos y con él las estadísticas de saturación.
"""

import hashlib
import re
import time
from datetime import date, timedelta

from grid_core.ingesta.boletin import ProyectoDeBoletin, extraer_proyecto
from grid_core.ingesta.descarga import CABECERAS_NAVEGADOR, descargar

BOLETIN = "BOCYL"
COMUNIDAD = "Castilla y León"
PLANTILLA = "https://bocyl.jcyl.es/boletin.do?fechaBoletin={fecha}"
ESPERA_SEGUNDOS = 1.0

# Sólo interesan los anuncios que hablan de generación o almacenamiento. El resto del
# boletín (subvenciones, nombramientos, oposiciones) se descarta antes de analizarlo.
INTERESA = re.compile(
    r"fotovoltaic|e[óo]lic|almacenamiento|hibridaci[óo]n|electrolizador|hidr[óo]geno",
    re.IGNORECASE,
)

_ETIQUETA = re.compile(r"<[^>]+>")
_SCRIPT = re.compile(r"<script.*?</script>|<style.*?</style>", re.S | re.I)


def _lineas_del_sumario(html: str) -> list[str]:
    """El texto de cada entrada del sumario, sin marcado."""
    limpio = _SCRIPT.sub(" ", html)
    plano = _ETIQUETA.sub("\n", limpio)
    from html import unescape

    vistas: set[str] = set()
    lineas = []
    for cruda in unescape(plano).split("\n"):
        linea = " ".join(cruda.split())
        # Menos de 80 caracteres no es el título de una disposición, es navegación.
        if len(linea) > 80 and linea not in vistas:
            vistas.add(linea)
            lineas.append(linea)
    return lineas


def huella(texto: str) -> str:
    """Identificador estable del anuncio, para no duplicar al recargar un día."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def proyectos_del_dia(dia: date) -> list[tuple[ProyectoDeBoletin, str]]:
    """Los proyectos publicados un día, cada uno con su huella."""
    url = PLANTILLA.format(fecha=dia.strftime("%d/%m/%Y"))
    html = descargar(url, cabeceras=CABECERAS_NAVEGADOR).decode("utf-8", errors="replace")

    salida = []
    for linea in _lineas_del_sumario(html):
        if not INTERESA.search(linea):
            continue
        proyecto = extraer_proyecto(linea)
        if proyecto is not None:
            salida.append((proyecto, huella(linea)))
    return salida


SQL = """
INSERT INTO tramitacion.proyecto_publicado
    (comunidad, provincia, municipio, promotor, denominacion, tecnologia, potencia_mw,
     fase, fecha_publicacion, boletin, referencia, url, nudo_declarado,
     potencia_dudosa)
VALUES (%(comunidad)s, %(provincia)s, %(municipio)s, %(promotor)s, %(denominacion)s,
        %(tecnologia)s, %(potencia_mw)s, %(fase)s, %(fecha)s, %(boletin)s,
        %(referencia)s, %(url)s, %(nudo)s, %(dudosa)s)
ON CONFLICT (boletin, referencia, fase) DO NOTHING
"""


def guardar(conn, dia: date, proyectos: list[tuple[ProyectoDeBoletin, str]]) -> int:
    url = PLANTILLA.format(fecha=dia.strftime("%d/%m/%Y"))
    guardados = 0
    with conn.cursor() as cur:
        for proyecto, referencia in proyectos:
            cur.execute(
                SQL,
                {
                    "comunidad": COMUNIDAD,
                    "provincia": proyecto.provincia,
                    "municipio": proyecto.municipio,
                    "promotor": proyecto.promotor,
                    "denominacion": proyecto.denominacion,
                    "tecnologia": proyecto.tecnologia,
                    # Se guarda la cifra literal para poder auditarla, pero marcada:
                    # los agregados deben excluirla en vez de sumar un imposible.
                    "potencia_mw": proyecto.potencia_mw,
                    "dudosa": proyecto.potencia_dudosa,
                    "fase": proyecto.fase,
                    "fecha": dia,
                    "boletin": BOLETIN,
                    "referencia": referencia,
                    "url": url,
                    "nudo": proyecto.nudo_declarado,
                },
            )
            guardados += cur.rowcount
    conn.commit()
    return guardados


def recorrer(conn, desde: date, hasta: date) -> dict[str, int]:
    """Carga un rango de días. Devuelve el recuento para poder auditar la pasada."""
    resumen = {"dias": 0, "dias_con_fallo": 0, "proyectos": 0}
    dia = desde
    while dia <= hasta:
        try:
            guardados = guardar(conn, dia, proyectos_del_dia(dia))
            resumen["dias"] += 1
            resumen["proyectos"] += guardados
        except Exception:
            # Un día que falla no puede parar la serie: se cuenta y se sigue, y el
            # recuento final delata si la pasada fue fiable o hay que repetirla.
            resumen["dias_con_fallo"] += 1
        dia += timedelta(days=1)
        time.sleep(ESPERA_SEGUNDOS)
    return resumen
