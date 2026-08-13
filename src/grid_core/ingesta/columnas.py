"""Normalización de las cabeceras de los CSV de las distribuidoras.

Cada distribuidora escribe las mismas columnas a su manera: notas al pie entre
corchetes, mayúsculas distintas, espacios sobrantes. Normalizar es lo que permite
que el motor sea uno solo y los conectores se limiten a declarar su mapeo.
"""

import re
import unicodedata


def normalizar(nombre: str) -> str:
    """Convierte una cabecera en una clave estable: 'Coordenada UTM X [1]' → 'coordenada_utm_x'."""
    texto = nombre.replace("﻿", "")
    texto = re.sub(r"\[\s*\d+\s*\]", " ", texto)
    texto = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    texto = re.sub(r"[^a-zA-Z0-9]+", "_", texto).strip("_").lower()
    return texto


def indexar(cabecera: list[str]) -> dict[str, int]:
    """Devuelve {clave normalizada: posición}. Los nombres repetidos reciben sufijo _2, _3…"""
    indice: dict[str, int] = {}
    vistos: dict[str, int] = {}
    for posicion, bruto in enumerate(cabecera):
        clave = normalizar(bruto)
        vistos[clave] = vistos.get(clave, 0) + 1
        if vistos[clave] > 1:
            clave = f"{clave}_{vistos[clave]}"
        indice[clave] = posicion
    return indice
