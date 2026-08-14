"""Lectura del fichero de capacidad de la red de transporte de REE.

Es otro mundo respecto a los CSV de las distribuidoras: Excel con cabecera de tres
niveles y celdas combinadas, y un formato que cambió en marzo de 2026 (de 57 a 83
columnas). Por eso las columnas se localizan por el TEXTO de su cabecera y nunca por
posición: el fichero volverá a cambiar.

Documentación oficial en docs/fuentes/REE-leyenda-capacidad-transporte.md
"""

import io
from dataclasses import dataclass, field

from openpyxl import load_workbook

from grid_core.dominio import CapacidadRdt, NudoRdt, ZonaRdt
from grid_core.ingesta.columnas import normalizar
from grid_core.ingesta.csv_distribuidora import numero

FILAS_DE_CABECERA = 3
SERVICIOS_REE = ("generacion", "almacenamiento")


def _hoja_de_capacidad(libro):
    """La hoja principal se ha llamado de tres formas distintas según el mes."""
    for nombre in libro.sheetnames:
        if "capacidad" in nombre.lower() and "leyenda" not in nombre.lower():
            return libro[nombre]
    return libro[libro.sheetnames[0]]


def _propagar(fila: list) -> list[str]:
    """Las celdas combinadas dejan None a la derecha: se hereda el último valor."""
    salida, ultimo = [], ""
    for celda in fila:
        if celda is not None and str(celda).strip():
            ultimo = str(celda).strip()
        salida.append(ultimo)
    return salida


def _celda_a_texto(celda) -> str:
    """Pasa una celda de Excel a texto sin perder precisión decimal.

    openpyxl devuelve números nativos: un entero 906 y un decimal 17.5. `numero()`
    espera el formato español (coma decimal, punto de millares), así que un float se
    reescribe antes de que `str()` lo estropee (17.5 → "175" si no se convierte).
    """
    if celda is None:
        return ""
    if isinstance(celda, bool):
        return str(celda)
    if isinstance(celda, (int, float)):
        texto = f"{celda:.6f}".rstrip("0").rstrip(".")
        return texto.replace(".", ",")
    return str(celda).strip()


def _leer(contenido: bytes):
    libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    hoja = _hoja_de_capacidad(libro)
    filas = [list(f) for f in hoja.iter_rows(values_only=True)]
    libro.close()
    return filas


def cabecera_aplanada(contenido: bytes) -> list[str]:
    """Devuelve una clave normalizada por columna, uniendo los tres niveles."""
    filas = _leer(contenido)
    if len(filas) < FILAS_DE_CABECERA:
        return []

    niveles = [_propagar(filas[i]) for i in range(FILAS_DE_CABECERA)]
    ancho = max(len(n) for n in niveles)

    claves = []
    for i in range(ancho):
        partes = []
        for nivel in niveles:
            valor = normalizar(nivel[i]) if i < len(nivel) else ""
            if valor and valor not in partes:
                partes.append(valor)
        claves.append("__".join(partes))
    return claves


def filas_de_capacidad(contenido: bytes) -> list[dict[str, str]]:
    """Las filas de datos, con la cabecera aplanada como claves."""
    filas = _leer(contenido)
    claves = cabecera_aplanada(contenido)
    salida = []
    for fila in filas[FILAS_DE_CABECERA:]:
        if not any(c is not None and str(c).strip() for c in fila):
            continue
        salida.append({
            clave: ("" if i >= len(fila) else _celda_a_texto(fila[i]))
            for i, clave in enumerate(claves)
        })
    return salida


def buscar_columna(claves: list[str], fragmentos: list[str]) -> str | None:
    """La clave que contiene TODOS los fragmentos. None si no está.

    Se busca por texto y no por posición porque el fichero cambió de 57 a 83 columnas
    en marzo de 2026 y volverá a cambiar. Si hay varias candidatas se toma la más corta,
    que es la más específica: entre 'margen__generacion__mges' y
    'margen__generacion__mges__algo_mas' interesa la primera.
    """
    candidatas = [c for c in claves if all(f in c for f in fragmentos)]
    if not candidatas:
        return None
    return min(candidatas, key=len)


@dataclass
class LoteTransporte:
    nudos: list[NudoRdt] = field(default_factory=list)
    capacidades: list[CapacidadRdt] = field(default_factory=list)
    columnas_no_encontradas: list[str] = field(default_factory=list)


def _tension_del_nombre(nombre: str) -> float | None:
    """'ABADES 400' → 400. El nivel de tensión va pegado al nombre del nudo."""
    partes = nombre.strip().rsplit(" ", 1)
    return numero(partes[-1]) if len(partes) == 2 else None


def leer_transporte(contenido: bytes, periodo: str) -> LoteTransporte:
    """Lee el fichero de capacidad de transporte y lo convierte a entidades del dominio."""
    filas = filas_de_capacidad(contenido)
    lote = LoteTransporte()
    if not filas:
        return lote

    claves = list(filas[0])

    def columna(*fragmentos: str) -> str | None:
        encontrada = buscar_columna(claves, list(fragmentos))
        if encontrada is None:
            lote.columnas_no_encontradas.append(" + ".join(fragmentos))
        return encontrada

    col_nudo = columna("nombre_y_tension_del_nudo")
    col_ccaa = columna("comunidad_autonoma")
    columnas = {
        servicio: {
            "mges": columna("margen", "total", servicio, "mges"),
            "mpe": columna("margen", "total", servicio, "mpe"),
            "lim_mges": columna("criterios_limitantes", servicio, "mges"),
            "lim_mpe": columna("criterios_limitantes", servicio, "mpe"),
        }
        for servicio in SERVICIOS_REE
    }

    if col_nudo is None:
        return lote

    for fila in filas:
        nombre = (fila.get(col_nudo) or "").strip()
        if not nombre:
            continue

        lote.nudos.append(NudoRdt(
            id=nombre,
            nombre=nombre,
            tension_kv=_tension_del_nombre(nombre),
            ccaa=(fila.get(col_ccaa) or "").strip() or None if col_ccaa else None,
        ))

        for servicio, cols in columnas.items():
            lote.capacidades.append(CapacidadRdt(
                nudo_id=nombre,
                periodo=periodo,
                servicio=servicio,
                margen_mges_mw=numero(fila.get(cols["mges"])) if cols["mges"] else None,
                margen_mpe_mw=numero(fila.get(cols["mpe"])) if cols["mpe"] else None,
                limitante_mges=(fila.get(cols["lim_mges"]) or "").strip() or None
                if cols["lim_mges"] else None,
                limitante_mpe=(fila.get(cols["lim_mpe"]) or "").strip() or None
                if cols["lim_mpe"] else None,
            ))

    return lote


def _hoja_de_zonas(libro):
    """La hoja del diccionario de zonas, localizada por texto y no por posición."""
    for nombre in libro.sheetnames:
        if "zonas" in nombre.lower():
            return libro[nombre]
    return None


def _columna_preferida(claves: list[str], candidatas: list[int]) -> int | None:
    """De varias columnas candidatas, prefiere la de GENERACIÓN.

    El criterio Estático parte el margen y la capacidad en columnas separadas de
    generación (GEN) y almacenamiento (ALM); el WSCR y el Dinámico traen una sola
    columna. Se busca el token 'gen' completo (con `split('_')`) y no una subcadena:
    'margen' ya contiene la secuencia de letras 'gen' y un `in` ingenuo colaría siempre.
    """
    if not candidatas:
        return None
    for i in candidatas:
        if "gen" in claves[i].split("_"):
            return i
    return candidatas[0]


def leer_zonas(contenido: bytes, periodo: str) -> list[ZonaRdt]:
    """Lee el diccionario de zonas de capacidad compartida (hoja `Zonas`).

    REE agrupa nudos en bolsas que comparten capacidad por criterio. La hoja trae dos
    secciones con cabeceras propias (la del criterio WSCR/Dinámico con una sola columna
    de margen, la del criterio Estático con margen partido en GEN/ALM), así que las
    columnas se localizan por TEXTO en cada cabecera y nunca por posición fija.
    """
    libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    hoja = _hoja_de_zonas(libro)
    if hoja is None:
        libro.close()
        return []
    filas = [list(f) for f in hoja.iter_rows(values_only=True)]
    libro.close()

    zonas: list[ZonaRdt] = []
    col_capacidad: int | None = None
    col_margen: int | None = None

    for fila in filas:
        primera = str(fila[0]).strip() if fila and fila[0] is not None else ""

        if primera == "Criterio":
            claves = [normalizar(str(c)) if c is not None else "" for c in fila]
            candidatas_capacidad = [
                i for i, c in enumerate(claves)
                if "capacidad" in c.split("_") and "zonal" in c.split("_")
            ]
            candidatas_margen = [
                i for i, c in enumerate(claves)
                if "margen" in c.split("_") and "zonal" in c.split("_")
            ]
            col_capacidad = _columna_preferida(claves, candidatas_capacidad)
            col_margen = _columna_preferida(claves, candidatas_margen)
            continue

        if not primera or col_margen is None:
            continue

        identificador = str(fila[1]).strip() if len(fila) > 1 and fila[1] is not None else ""
        if not identificador:
            continue

        denominacion = str(fila[2]).strip() if len(fila) > 2 and fila[2] is not None else ""
        nudos = [n.strip() for n in denominacion.split(",") if n.strip()]

        capacidad_mw = (
            numero(_celda_a_texto(fila[col_capacidad]))
            if col_capacidad is not None and col_capacidad < len(fila)
            else None
        )
        margen_mw = numero(_celda_a_texto(fila[col_margen])) if col_margen < len(fila) else None

        zonas.append(ZonaRdt(
            id=identificador,
            periodo=periodo,
            criterio=primera,
            capacidad_mw=capacidad_mw,
            margen_mw=margen_mw,
            nudos=nudos,
        ))

    return zonas
