"""El filtro de oportunidades: de toda la red, las que cumplen tus criterios.

Es lo que se ve en el mapa. Coge los nudos con capacidad, les aplica los parámetros del
usuario y devuelve tres grupos, no dos:

- **viables**: cumplen
- **descartados**: no cumplen, y se dice por qué
- **sin determinar**: no se pudo comprobar algo bloqueante

El tercero existe a propósito. Un nudo cuyas capas no respondieron puede ser perfectamente
bueno, y meterlo entre los descartados sería perderlo sin que nadie se entere. Se muestra
aparte para que quien decide sepa que ahí hay algo que mirar a mano.

Cada nudo llega además con su **dictamen**: lo que la ley dice de un proyecto de ese tamaño
en esa comunidad y a esa tensión. Y ahí hay una distinción que decide si el mapa sirve o
no sirve:

- Un bloqueo **absoluto** descarta. Que un almacenamiento no pueda expropiar pasa en toda
  España; mover el proyecto a otro nudo no lo arregla.
- Un bloqueo **condicionado** NO descarta, alerta. Que La Rioja prohíba la fotovoltaica en
  el paisaje del vino depende de dónde caiga exactamente el proyecto. Descartar por eso
  tiraría media comunidad sin haberla mirado.

El dictamen se puede desactivar. Es el motor de quien lo usa, no el nuestro: quien solo
quiera el filtro técnico debe poder pedirlo.
"""

from dataclasses import dataclass, field

from grid_core.analisis.criterio import Umbrales, Veredicto, evaluar
from grid_core.analisis.dictamen import dictamen_de
from grid_core.motor.parametros import Parametros


@dataclass
class Candidato:
    """Un nudo con lo que se sabe de él."""

    id: str
    nombre: str
    provincia: str
    ambito: str
    capacidad_mw: float
    superficie_libre_ha: float
    distancia_nudo_m: float
    bloqueantes_comprobados: bool
    bloqueantes_encontrados: tuple[str, ...] = ()
    tension_kv: float | None = None
    # Sin comunidad no hay dictamen: la normativa que aplica depende de ella. Se deja
    # opcional para no romper a quien ya usaba el filtro solo con datos de red.
    comunidad: str | None = None


@dataclass
class Evaluado:
    candidato: Candidato
    veredicto: Veredicto
    dictamen: object | None = None


@dataclass
class Resultado:
    viables: list[Evaluado] = field(default_factory=list)
    # Cumplen lo técnico pero no llegan a la rentabilidad pedida. No son un no: cambian
    # con el mercado o con una oferta mejor. Contarlos como viables hacía que subir la
    # TIR mínima no cambiara nada y pareciese que el filtro no funcionaba.
    marginales: list[Evaluado] = field(default_factory=list)
    descartados: list[Evaluado] = field(default_factory=list)
    sin_determinar: list[Evaluado] = field(default_factory=list)
    supuestos: str = ""

    def resumen(self) -> dict[str, int]:
        return {
            "viables": len(self.viables),
            "marginales": len(self.marginales),
            "descartados": len(self.descartados),
            "sin_determinar": len(self.sin_determinar),
            # Cuántos siguen en juego pero arrastran algo que hay que comprobar sobre el
            # terreno. No son un no: son el trabajo que queda por hacer.
            "con_alertas_juridicas": len(self.con_alertas_juridicas()),
        }

    def con_alertas_juridicas(self) -> list:
        """Los que siguen vivos pero traen un bloqueo que depende de dónde caigan."""
        return [
            e for e in self.viables + self.marginales
            if e.dictamen is not None and e.dictamen.bloqueantes_a_comprobar
        ]

    def sin_alertas_juridicas(self) -> list:
        """Los que se pueden mirar sin diligencia debida pendiente."""
        return [
            e for e in self.viables + self.marginales
            if e.dictamen is None or not e.dictamen.bloqueantes_a_comprobar
        ]


def _dictamen_del(candidato: Candidato, potencia_mw: float, tecnologia: str):
    """El dictamen de este nudo, o None si no se puede emitir.

    Un nudo sin comunidad o sin tensión no se puede dictaminar. Y si su comunidad no tiene
    normativa cargada, se devuelve None en vez de propagar el error: un nudo mal etiquetado
    no puede tumbar la búsqueda entera.
    """
    if not candidato.comunidad or candidato.tension_kv is None:
        return None
    try:
        return dictamen_de(
            comunidad=candidato.comunidad,
            tecnologia=tecnologia,
            potencia_mw=potencia_mw,
            tension_kv=candidato.tension_kv,
        )
    except (KeyError, ValueError):
        return None


def filtrar(
    candidatos: list[Candidato],
    potencia_mw: float,
    parametros: Parametros,
    tir_por_candidato: dict[str, float] | None = None,
    con_dictamen: bool = True,
    configuracion=None,
) -> Resultado:
    """Aplica los criterios del usuario a todos los nudos.

    `tir_por_candidato` es opcional: sin él, el veredicto llega hasta lo técnico y lo dice.

    `con_dictamen` permite quedarse solo con el filtro técnico. Es el motor de quien lo
    usa: si alguien quiere ver la red sin la capa jurídica encima, debe poder.

    `configuracion` decide qué criterios discriminan. Sin ella se comprueban todos, que es
    lo que debe pasar cuando nadie ha configurado nada: quien no configura, no renuncia.
    """
    activos = configuracion.activos if configuracion is not None else None
    # Lo que el usuario aporta sustituye al dato que el sistema no tiene. Sin esto, un
    # criterio activo y sin datos no filtraría nada, y el motor perdería precisamente la
    # función para la que existe.
    aportado_superficie = (
        configuracion.valor_aportado("superficie_disponible")
        if configuracion is not None else None
    )
    tires = tir_por_candidato or {}
    umbrales = Umbrales(
        tir_minima=parametros.tir_minima, holgura_suelo=parametros.holgura_suelo,
        modo=parametros.modo,
    )
    resultado = Resultado(supuestos=parametros.aviso_de_supuestos())

    for candidato in candidatos:
        veredicto = evaluar(
            tecnologia=parametros.tecnologia,
            potencia_mw=potencia_mw,
            capacidad_nudo_mw=candidato.capacidad_mw,
            superficie_libre_ha=(
                aportado_superficie if aportado_superficie is not None
                else candidato.superficie_libre_ha
            ),
            distancia_nudo_m=candidato.distancia_nudo_m,
            tir=tires.get(candidato.id),
            bloqueantes_comprobados=candidato.bloqueantes_comprobados,
            bloqueantes_encontrados=candidato.bloqueantes_encontrados,
            umbrales=umbrales,
            criterios_activos=activos,
        )

        dictamen = (
            _dictamen_del(candidato, potencia_mw, parametros.tecnologia)
            if con_dictamen else None
        )

        # Un bloqueo absoluto manda sobre el veredicto técnico: por bueno que sea el nudo,
        # ahí no se puede hacer ese proyecto, y decir que es viable sería engañar.
        if dictamen is not None and dictamen.bloqueantes_absolutos:
            veredicto = Veredicto(
                decision="descartada",
                motivos=[
                    f"{a.titulo} ({a.norma}, {a.articulo})"
                    for a in dictamen.bloqueantes_absolutos
                ],
            )

        evaluado = Evaluado(candidato, veredicto, dictamen)
        if veredicto.decision == "sin_determinar":
            resultado.sin_determinar.append(evaluado)
        elif veredicto.decision == "marginal":
            resultado.marginales.append(evaluado)
        elif veredicto.decision in ("viable", "viable_tecnicamente"):
            resultado.viables.append(evaluado)
        else:
            resultado.descartados.append(evaluado)

    # Lo grande primero: es lo que mira cualquiera al abrir el mapa.
    resultado.viables.sort(key=lambda e: -e.candidato.capacidad_mw)
    resultado.marginales.sort(key=lambda e: -e.candidato.capacidad_mw)
    return resultado
