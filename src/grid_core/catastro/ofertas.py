"""Parcelas en venta o alquiler, vengan de donde vengan.

El sistema ya sabe casi todo de un trozo de suelo: dónde está, cuánto mide, qué
clasificación urbanística tiene, qué afecciones le tocan y a qué distancia queda del nudo.
Lo único que le falta es si está disponible y a qué precio, y eso solo lo sabe quien la
vende.

Este módulo es **agnóstico del proveedor** a propósito. Da igual que el dato llegue por una
API con credenciales, en un CSV que pase un broker o en una hoja que rellene el propio
promotor: todos entran por la misma puerta, con su origen anotado, y el motor no nota la
diferencia. Así el día que haya acuerdo con un portal es conectar, no desarrollar.

Cada proveedor declara si su uso está autorizado. No es burocracia: es lo que impide que
entre dato de una fuente cuyos términos no lo permiten y que eso acabe en el informe de un
cliente.
"""

from dataclasses import dataclass

REGIMENES = ("compra", "arrendamiento")


@dataclass
class Proveedor:
    nombre: str
    tipo: str          # api | acuerdo | csv | usuario
    autorizado: bool
    notas: str = ""

    def puede_usarse(self) -> bool:
        return self.autorizado


@dataclass
class OfertaSuelo:
    referencia_catastral: str
    importe_eur: float
    regimen: str
    origen: str
    fecha: str = ""
    url: str = ""      # para devolver al usuario a la fuente original
    superficie_ha: float | None = None

    def __post_init__(self):
        if not self.referencia_catastral:
            raise ValueError(
                "hace falta la referencia catastral: es la llave que enlaza la oferta con "
                "todo lo que el sistema ya sabe de ese suelo"
            )
        if not self.origen:
            raise ValueError(
                "toda oferta necesita origen: sin él no se puede actualizar, ni "
                "contrastar, ni defender ante un cliente"
            )
        if self.regimen not in REGIMENES:
            raise ValueError(f"régimen debe ser uno de {REGIMENES}")

    def eur_por_ha(self) -> float | None:
        if not self.superficie_ha:
            return None
        return self.importe_eur / self.superficie_ha


def coste_del_suelo(oferta: OfertaSuelo, anios: int) -> float:
    """Lo que cuesta el suelo a lo largo del proyecto.

    Una compra se paga una vez; un arrendamiento, cada año. Una renta que parece barata
    puede salir más cara que comprar en un proyecto de veinticinco años, y el motor tiene
    que verlo.
    """
    if oferta.regimen == "arrendamiento":
        return oferta.importe_eur * anios
    return oferta.importe_eur


def normalizar_oferta(
    crudo: dict, mapeo: dict[str, str], origen: str, equivalencias: dict | None = None
) -> OfertaSuelo:
    """Traduce lo que traiga un proveedor al formato del motor.

    `mapeo` dice qué campo suyo corresponde a cada uno nuestro, y `equivalencias` traduce
    sus valores a los nuestros ("venta" → "compra"). Añadir un proveedor es añadir un
    mapeo, no tocar código.
    """
    equivalencias = equivalencias or {}

    def leer(campo: str):
        valor = crudo.get(mapeo.get(campo, campo))
        return equivalencias.get(valor, valor)

    return OfertaSuelo(
        referencia_catastral=str(leer("referencia_catastral") or ""),
        importe_eur=float(leer("importe_eur") or 0),
        regimen=str(leer("regimen") or ""),
        origen=origen,
        fecha=str(leer("fecha") or ""),
        url=str(leer("url") or ""),
        superficie_ha=float(leer("superficie_ha")) if leer("superficie_ha") else None,
    )
