"""De superficie implantable a potencia instalable: el eslabón que faltaba.

El sistema ya sabía cuánta superficie queda libre de restricciones. Lo que no sabía es qué
significa eso en megavatios, que es la pregunta con la que empieza cualquier conversación
de inversión: «aquí caben X MW».

Hay una división deliberada entre lo que decide el usuario y lo que no.

**Lo que pone el usuario**, porque son decisiones suyas y no verdades técnicas:

- El *radio de búsqueda*: hasta dónde está dispuesto a alejarse del punto de conexión. Es
  una decisión económica (cuesta línea) y de gestión (más propietarios con los que tratar).
- El *porcentaje de ocupación*: qué parte de la superficie DISPONIBLE cree que va a poder
  usar de verdad. Ojo con esto, porque es fácil descontar dos veces: la geometría interna de
  la planta (caminos, separación entre filas, retranqueos) YA está dentro del ratio de
  hectáreas por megavatio del catálogo. Lo que la ocupación descuenta es otra cosa: que la
  superficie disponible casi nunca es contigua ni entera aprovechable, porque está repartida
  en parcelas de dueños distintos, con formas imposibles y trozos inservibles.

**Lo que NO pone el usuario**: el ratio de hectáreas por megavatio. Sale del catálogo de
tecnologías del sistema. Dejarlo abierto invitaría a inflar la potencia con un número
optimista, y esa cifra acabaría en un modelo financiero con aspecto de dato técnico.
"""

from grid_core.analisis.tecnologias import TECNOLOGIAS

# Ocupación por defecto. No es un valor sagrado ni sale de ninguna norma: es un punto de
# partida conservador para que quien no sepa qué poner no salga con una potencia inflada.
# Se cambia en la configuración, que es donde deben vivir las hipótesis de cada uno.
OCUPACION_POR_DEFECTO = 0.7


def _validar_ocupacion(ocupacion: float) -> None:
    if not 0 <= ocupacion <= 1:
        raise ValueError(
            f"ocupación imposible: {ocupacion}. Tiene que estar entre 0 y 1; ocupar el "
            f"{ocupacion:.0%} de una parcela no es optimismo, es un error de quien lo pide."
        )


def _ha_por_mw(tecnologia: str) -> float:
    """El ratio del catálogo. Revienta si la tecnología no existe, a propósito."""
    if tecnologia not in TECNOLOGIAS:
        raise KeyError(
            f"tecnología desconocida: '{tecnologia}'. Inventar un ratio daría una potencia "
            f"con aspecto de dato técnico y sin nada detrás."
        )
    return TECNOLOGIAS[tecnologia].ha_por_mw


def potencia_instalable_mw(
    superficie_ha: float,
    tecnologia: str,
    ocupacion: float = OCUPACION_POR_DEFECTO,
) -> float:
    """Cuántos megavatios caben en esa superficie con esa ocupación.

    Con ocupación plena es la inversa exacta de `superficie_necesaria_ha`: si 20 MW piden X
    hectáreas, X hectáreas dan 20 MW. Que las dos operaciones cuadren no es estético — si no
    cuadraran, el sistema diría cosas distintas según por dónde se le preguntara.

    Con ocupación menor, el resultado baja: no porque la planta ocupe menos, sino porque se
    supone que solo una parte de la superficie disponible es aprovechable de verdad.
    """
    _validar_ocupacion(ocupacion)
    if superficie_ha <= 0:
        return 0.0
    return (superficie_ha * ocupacion) / _ha_por_mw(tecnologia)


def superficie_para(
    potencia_mw: float,
    tecnologia: str,
    ocupacion: float = OCUPACION_POR_DEFECTO,
) -> float:
    """Cuánta superficie hace falta para esa potencia con esa ocupación.

    La pregunta al revés, que es la que hace quien ya sabe qué quiere construir: «quiero
    30 MW, ¿cuánto suelo necesito buscar?». Ocupar menos exige más superficie, y eso hay
    que poder verlo antes de salir a negociar con propietarios.
    """
    _validar_ocupacion(ocupacion)
    if potencia_mw <= 0:
        return 0.0
    if ocupacion == 0:
        raise ValueError(
            "con ocupación cero no cabe nada: no hay superficie que valga."
        )
    return (potencia_mw * _ha_por_mw(tecnologia)) / ocupacion
