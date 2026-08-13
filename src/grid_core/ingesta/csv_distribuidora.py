"""Lectura de los CSV de capacidad de las distribuidoras.

Sin pandas a propósito: los ficheros son pequeños y aquí importa el control fino
sobre la codificación y sobre las columnas repetidas, que pandas resuelve a su manera.
"""

import csv
from pathlib import Path

from grid_core.ingesta.columnas import indexar

CODIFICACIONES = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


def numero(valor) -> float | None:
    """Convierte '535771,67' en 535771.67. Devuelve None si no es un número."""
    if valor is None:
        return None
    texto = str(valor).strip().replace(".", "").replace(",", ".")
    if not texto:
        return None
    try:
        return float(texto)
    except ValueError:
        return None


def _texto_del_fichero(ruta: Path) -> str:
    """Lee el fichero probando codificaciones. e-distribución pasó de Latin-1 a UTF-8 en dic-2025."""
    crudo = Path(ruta).read_bytes()
    for codificacion in CODIFICACIONES:
        try:
            return crudo.decode(codificacion)
        except UnicodeDecodeError:
            continue
    return crudo.decode("utf-8", errors="replace")


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    """Devuelve las filas como diccionarios de clave normalizada a valor en texto."""
    texto = _texto_del_fichero(ruta)
    lector = csv.reader(texto.splitlines(), delimiter=";")
    filas_brutas = [f for f in lector if any(c.strip() for c in f)]
    if not filas_brutas:
        return []

    indice = indexar(filas_brutas[0])
    salida = []
    for fila in filas_brutas[1:]:
        salida.append(
            {clave: (fila[pos].strip() if pos < len(fila) else "") for clave, pos in indice.items()}
        )
    return salida
