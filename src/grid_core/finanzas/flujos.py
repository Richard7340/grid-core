"""Cómo cobra y cómo paga cada tecnología.

No existe "el ingreso de un proyecto". Una fotovoltaica vende a mercado, puede tener un
PPA y cobra garantías de origen. Un BESS gana con el arbitraje, con la banda de regulación
secundaria y con restricciones técnicas, y a la vez **paga** por la energía que carga y
por sus peajes. Un electrolizador o un centro de datos son sobre todo coste de compra.

Reducir esto a un número por MWh es lo que hace que un modelo no se parezca al negocio.
Aquí cada flujo se declara por separado, y el catálogo dice además **cuáles tenemos
medidos y cuáles no**. Esa marca importa: un flujo que se cuenta como cero sin avisar
subestima los ingresos o infla la rentabilidad, según de qué lado esté.

Añadir una forma de cobrar es añadir una entrada aquí. El motor no cambia.
"""

from dataclasses import dataclass


@dataclass
class Flujo:
    tecnologia: str
    concepto: str
    unidad: str
    es_ingreso: bool
    # Si el sistema tiene hoy con qué calcularlo. Ver `como_conseguirlo` si no.
    tenemos_dato: bool
    como_conseguirlo: str = ""
    notas: str = ""


CATALOGO_FLUJOS: list[Flujo] = [
    # ── Generación renovable ────────────────────────────────────────────────
    Flujo("FV", "venta a mercado diario", "EUR/MWh", True, True,
          notas="precio de OMIE ajustado por el factor de captura de la tecnología"),
    Flujo("FV", "PPA de venta", "EUR/MWh", True, True,
          notas="lo aporta el usuario: precio, años y cobertura"),
    Flujo("FV", "garantías de origen", "EUR/MWh", True, False,
          como_conseguirlo="mercado bilateral, sin precio público de referencia"),
    Flujo("FV", "peajes de generación", "EUR/MWh", False, False,
          como_conseguirlo="peaje de acceso a la red de transporte, publicado por la CNMC"),
    Flujo("EOL", "venta a mercado diario", "EUR/MWh", True, True),
    Flujo("EOL", "PPA de venta", "EUR/MWh", True, True),
    Flujo("EOL", "garantías de origen", "EUR/MWh", True, False,
          como_conseguirlo="mercado bilateral, sin precio público de referencia"),

    # ── Almacenamiento ──────────────────────────────────────────────────────
    Flujo("BESS", "arbitraje en el mercado diario", "EUR/MWh", True, True,
          notas="medible con el histórico de OMIE: comprar barato y vender caro"),
    Flujo("BESS", "banda de regulación secundaria", "EUR/MW/anio", True, False,
          como_conseguirlo="mercado de banda de REE; hay precios publicados en ESIOS, "
                           "que pide token"),
    Flujo("BESS", "energía de regulación terciaria y RR", "EUR/MWh", True, False,
          como_conseguirlo="mercados de balance de REE, vía ESIOS"),
    Flujo("BESS", "restricciones técnicas", "EUR/MWh", True, False,
          como_conseguirlo="depende del nudo y del año; muy variable"),
    Flujo("BESS", "PPA de venta", "EUR/MWh", True, True),
    Flujo("BESS", "compra de energía de carga", "EUR/MWh", False, True,
          notas="el otro lado del arbitraje: sale del mismo histórico de OMIE"),
    Flujo("BESS", "peajes y cargos de la energía cargada", "EUR/MWh", False, False,
          como_conseguirlo="peajes de acceso publicados por la CNMC. Pesan mucho en un "
                           "BESS y olvidarlos infla la rentabilidad"),

    # ── Consumo ─────────────────────────────────────────────────────────────
    Flujo("DC", "compra de energía", "EUR/MWh", False, True,
          notas="precio de OMIE con el perfil de consumo del centro"),
    Flujo("DC", "PPA de compra", "EUR/MWh", False, True),
    Flujo("DC", "peajes y cargos", "EUR/MWh", False, False,
          como_conseguirlo="peajes de acceso publicados por la CNMC según tensión"),
    Flujo("H2", "compra de energía", "EUR/MWh", False, True),
    Flujo("H2", "PPA de compra", "EUR/MWh", False, True),
    Flujo("H2", "peajes y cargos", "EUR/MWh", False, False,
          como_conseguirlo="peajes de acceso publicados por la CNMC según tensión"),
    Flujo("H2", "venta de hidrógeno", "EUR/kg", True, False,
          como_conseguirlo="mercado incipiente sin referencia pública consolidada; lo "
                           "aporta el usuario o su offtaker"),
]


def flujos_de(tecnologia: str) -> list[Flujo]:
    return [f for f in CATALOGO_FLUJOS if f.tecnologia == tecnologia]


def resultado_anual(
    flujos: list[Flujo],
    valores: dict[str, float],
    energia_mwh: float,
    solo_disponibles: bool = False,
) -> float:
    """Ingresos menos costes de un año, en euros.

    Si falta el valor de algún flujo, se niega a calcular salvo que se pida explícitamente
    lo contrario. Contar como cero un ingreso desconocido subestima el proyecto; contar
    como cero un coste desconocido lo infla. Ninguna de las dos es aceptable por defecto.
    """
    faltan = [f.concepto for f in flujos if f.concepto not in valores]
    if faltan and not solo_disponibles:
        raise ValueError(
            f"sin valor para: {', '.join(faltan)}. Pásalos, o pide solo_disponibles=True "
            f"asumiendo que el resultado queda incompleto"
        )

    total = 0.0
    for flujo in flujos:
        if flujo.concepto not in valores:
            continue
        importe = valores[flujo.concepto] * energia_mwh
        total += importe if flujo.es_ingreso else -importe
    return total
