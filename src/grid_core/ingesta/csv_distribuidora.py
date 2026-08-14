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


def _celda_a_texto(celda) -> str:
    """Pasa una celda de Excel al mismo formato que traen los CSV españoles.

    openpyxl devuelve números nativos (10.88), pero el resto del sistema espera el
    formato de los ficheros españoles, donde el decimal es la coma y el punto separa
    millares. Sin igualarlo, `numero()` leía "10.88" como 1088 y las capacidades salían
    disparadas a órdenes de magnitud absurdos.

    Se redondea a seis decimales porque los flotantes arrastran ruido binario: el 10,88
    del fichero llega como 10.879999999999999.
    """
    if celda is None:
        return ""
    if isinstance(celda, bool):
        return str(celda)
    if isinstance(celda, (int, float)):
        texto = f"{celda:.6f}".rstrip("0").rstrip(".")
        return texto.replace(".", ",")
    return str(celda).strip()


def es_xlsx(contenido: bytes) -> bool:
    """Un .xlsx es un zip: empieza por 'PK'. Se mira el contenido, no el nombre del fichero."""
    return contenido[:2] == b"PK"


def _leer_xlsx(contenido: bytes) -> list[dict[str, str]]:
    """Lee la primera hoja de un XLSX con las mismas claves normalizadas que un CSV.

    UFD publica su histórico en XLSX y solo el mes corriente en CSV, así que sin esto
    no hay forma de recuperar sus meses anteriores.
    """
    import io

    from openpyxl import load_workbook

    libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    hoja = libro[libro.sheetnames[0]]

    filas_brutas = []
    for fila in hoja.iter_rows(values_only=True):
        valores = [_celda_a_texto(celda) for celda in fila]
        if any(valores):
            filas_brutas.append(valores)
    libro.close()

    if not filas_brutas:
        return []

    indice = indexar(filas_brutas[0])
    return [
        {clave: (fila[pos] if pos < len(fila) else "") for clave, pos in indice.items()}
        for fila in filas_brutas[1:]
    ]


def leer_tabla(contenido: bytes) -> list[dict[str, str]]:
    """Lee un fichero de capacidad, sea CSV o XLSX, decidiendo por su contenido."""
    if es_xlsx(contenido):
        return _leer_xlsx(contenido)

    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as temporal:
        temporal.write(contenido)
        ruta = Path(temporal.name)
    try:
        return leer_csv(ruta)
    finally:
        ruta.unlink(missing_ok=True)
