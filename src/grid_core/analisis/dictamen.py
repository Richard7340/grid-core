"""El dictamen: todo lo que hay que saber de un proyecto, en un sitio.

Esta es la pieza que junta capas que hasta ahora vivían separadas: qué prohíbe la comunidad
autónoma, qué exige la red por el tamaño del proyecto, si se puede expropiar el suelo y qué
ventanas hay abiertas. Ninguna de esas respuestas sirve sola, y esa es exactamente la razón
de que este módulo exista.

Un abogado con el BOE delante no ve que un proyecto de 20 MW en un nudo de 132 kV es tipo D
y arrastra reactiva en régimen completo. Un ingeniero con el mapa de nudos no ve que en La
Rioja hay suelo donde la fotovoltaica está prohibida. Y ninguno de los dos ve que un
almacenamiento sin generación no tiene con qué expropiar, porque eso solo se sabe siguiendo
la historia de un artículo que estuvo vigente veintinueve días.

Dos reglas gobiernan el diseño:

- **Los avisos van ordenados por gravedad.** Lo que impide hacer el proyecto va primero; lo
  que solo lo encarece, después; lo que se puede aprovechar, al final. Mezclarlos haría que
  un canon del 1% pareciese tan grave como una prohibición de emplazamiento.

- **Lo que no se sabe se dice.** Cuando la respuesta es una laguna legal, el dictamen la
  marca como laguna en vez de elegir por su cuenta. Un dictamen que resuelve lo que la ley
  no resuelve no es más útil: es más peligroso.
"""

from dataclasses import dataclass, field

from grid_core.autoconsumo.proximidad import (
    criterio, criterios_aplicables, ventana_de_concurso,
)
from grid_core.finanzas.expropiacion import puede_expropiar, umbral_de_acuerdo
from grid_core.red.codigos import categoria_de, detalle_de_escalon, exigencias_de
from grid_core.comunidades import canonica
from grid_core.tramitacion.carga import fichas

# Orden de lectura: primero lo que cierra la puerta, al final lo que se puede aprovechar.
ORDEN_GRAVEDAD = {"bloqueante": 0, "coste": 1, "ventana": 2, "atencion": 3}

# Qué tipos de condición dependen de DÓNDE se ponga el proyecto. Las otras (societarias,
# económicas) dependen del promotor y viajan con él a cualquier emplazamiento.
TIPOS_LIGADOS_AL_EMPLAZAMIENTO = ("ubicacion", "suelo")

# Cerca del umbral de categoría conviene avisar: entre 4,9 y 5,1 MW hay seis requisitos de
# diferencia, y bajar un poco la potencia puede salir muy a cuenta.
MARGEN_AVISO_UMBRAL_MW = 1.0
UMBRAL_CATEGORIA_C_MW = 5.0


@dataclass
class Aviso:
    """Algo que quien decide tiene que saber, con la norma para poder defenderlo."""

    gravedad: str  # bloqueante | coste | ventana | atencion
    titulo: str
    detalle: str
    norma: str
    articulo: str = ""
    # Si este aviso depende de DÓNDE caiga el proyecto. Que La Rioja prohíba la
    # fotovoltaica en el paisaje del vino sí depende del sitio, y por eso no descarta el
    # nudo: obliga a comprobarlo sobre el terreno. Que una tecnología no pueda expropiar
    # no depende del sitio, pero tampoco impide el proyecto: obliga a cerrarlo por acuerdo.
    condicionado_a_ubicacion: bool = False


@dataclass
class Dictamen:
    comunidad: str
    tecnologia: str
    potencia_mw: float
    tension_kv: float
    categoria_red: str | None = None
    avisos: list = field(default_factory=list)
    # No hay ni una cifra publicada con respaldo de lo que cuesta cumplir los códigos de
    # red. Se deja explícito para que nadie confunda el hueco con un cero.
    coste_estimado_eur: float | None = None

    @property
    def hay_bloqueantes(self) -> bool:
        return any(a.gravedad == "bloqueante" for a in self.avisos)

    @property
    def bloqueantes_absolutos(self) -> list:
        """Bloqueos que no admiten comprobación sobre el terreno: descartan el nudo.

        Hoy está vacío a propósito, y conviene saber por qué. Se probó a meter aquí el
        «no puede expropiar» y descartaba 1.170 nudos de 1.371, cuando en realidad ese
        aviso solo obliga a cerrar el suelo por acuerdo. El mecanismo se mantiene para
        cuando aparezca un bloqueo que de verdad impida el proyecto en cualquier sitio.
        """
        return [
            a for a in self.avisos
            if a.gravedad == "bloqueante" and not a.condicionado_a_ubicacion
        ]

    @property
    def bloqueantes_a_comprobar(self) -> list:
        """Los que dependen de dónde caiga el proyecto. No descartan: obligan a mirar."""
        return [
            a for a in self.avisos
            if a.gravedad == "bloqueante" and a.condicionado_a_ubicacion
        ]

    def por_gravedad(self, gravedad: str) -> list:
        return [a for a in self.avisos if a.gravedad == gravedad]


def _ficha_de(comunidad: str) -> dict:
    """La ficha de esa comunidad, venga el nombre como venga.

    Canonizar aquí no es un detalle: los nudos guardan «Comunidad de Madrid» y la
    normativa «Madrid», y sin esta traducción el cruce fallaba EN SILENCIO. Aparecían
    197 nudos como si no tuviéramos su normativa, teniéndola entera.
    """
    nombre = canonica(comunidad)
    for f in fichas():
        if f["comunidad"] == nombre:
            return f
    raise KeyError(
        f"no hay normativa cargada para '{nombre}'. Dictaminar sin ella daría un "
        f"informe incompleto que parecería completo."
    )


def _avisos_de_suelo(ficha: dict, tecnologia: str) -> list:
    """Lo que la comunidad prohíbe o cobra. Solo lo bloqueante y lo económico."""
    avisos = []
    for c in ficha.get("condiciones", []):
        # Una condición atada a otra tecnología no aplica; sin tecnología, aplica a todas.
        if c.get("tecnologia") and c["tecnologia"] != tecnologia:
            continue
        if c.get("bloqueante"):
            ligado_al_sitio = c["tipo"] in TIPOS_LIGADOS_AL_EMPLAZAMIENTO
            avisos.append(Aviso(
                # Solo lo ligado al emplazamiento puede bloquear un NUDO. Una condición
                # societaria (por ejemplo, exigir tres años de experiencia al promotor)
                # viaja con quien promueve y no dice nada del sitio: tratarla como
                # bloqueo geográfico descartaría nudos perfectamente buenos.
                gravedad="bloqueante" if ligado_al_sitio else "atencion",
                titulo=f"Condición bloqueante de {ficha['comunidad']} ({c['tipo']})",
                detalle=c["descripcion"],
                norma=_titulo_de_norma(ficha, c["norma"]),
                articulo=c.get("articulo", ""),
                condicionado_a_ubicacion=ligado_al_sitio,
            ))
        elif c["tipo"] == "economica" and c.get("valor"):
            avisos.append(Aviso(
                gravedad="coste",
                titulo=f"Carga económica de {ficha['comunidad']}",
                detalle=f"{c['valor']} {c.get('unidad', '')} — {c['descripcion']}",
                norma=_titulo_de_norma(ficha, c["norma"]),
                articulo=c.get("articulo", ""),
            ))
    return avisos


def _titulo_de_norma(ficha: dict, clave: str) -> str:
    for n in ficha["normas"]:
        if n["clave"] == clave:
            return n["titulo"]
    return clave


def _avisos_de_suelo_expropiable(comunidad: str, tecnologia: str) -> list:
    """Si hay palanca sobre el suelo, y qué hace falta para usarla."""
    avisos = []
    try:
        facultad = puede_expropiar(tecnologia)
    except KeyError:
        return avisos

    if facultad.puede is False:
        avisos.append(Aviso(
            # NO es "bloqueante": no impide el proyecto, obliga a cerrarlo por acuerdo.
            # Marcarlo como bloqueante descartaba 1.170 nudos de 1.371 en una prueba con
            # datos reales, que es justo el error que esta clasificación quiere evitar.
            gravedad="atencion",
            titulo="Esta tecnología NO puede expropiar",
            detalle=facultad.nota,
            norma=facultad.norma,
            articulo=facultad.articulo,
            # Es una propiedad de la tecnología, no del emplazamiento: mover el proyecto
            # a otro nudo no lo arregla.
            condicionado_a_ubicacion=False,
        ))
        return avisos

    if facultad.puede is None:
        avisos.append(Aviso(
            gravedad="atencion",
            titulo="Laguna legal sobre la facultad de expropiar",
            detalle=facultad.nota,
            norma=facultad.norma,
            articulo=facultad.articulo,
        ))
        return avisos

    try:
        umbral = umbral_de_acuerdo(tecnologia, comunidad=comunidad)
    except KeyError:
        return avisos

    fincas = (
        f" y del {umbral['pct_fincas']}% de las FINCAS"
        if umbral.get("pct_fincas") else ""
    )
    avisos.append(Aviso(
        gravedad="coste",
        titulo="Hace falta acuerdo previo con los propietarios",
        detalle=(
            f"Hay que acreditar acuerdos sobre el {umbral['pct_superficie']}% de la "
            f"superficie{fincas} ANTES de pedir la utilidad pública. {umbral['si_no_se_alcanza']}"
        ),
        norma=umbral["norma"],
        articulo=umbral["articulo"],
    ))
    return avisos


def _avisos_de_red(potencia_mw: float, tension_kv: float, tecnologia: str) -> list:
    """Lo que exige la red por el tamaño, y dónde salta el presupuesto."""
    avisos = []
    e = exigencias_de(potencia_mw=potencia_mw, tension_kv=tension_kv, tecnologia=tecnologia)

    for nombre in e.escalones:
        detalle = detalle_de_escalon(nombre)
        avisos.append(Aviso(
            gravedad="coste",
            titulo=f"Cruza el escalón de {nombre.replace('_', ' ')}",
            detalle=f"{detalle['que_cambia']} {detalle['por_que_importa']}",
            norma=detalle["norma"],
            articulo=detalle["articulo"],
        ))

    # Solo tiene sentido sugerir bajar la potencia si la tensión no fuerza ya el tipo D.
    cerca_del_umbral = (
        UMBRAL_CATEGORIA_C_MW < potencia_mw <= UMBRAL_CATEGORIA_C_MW + MARGEN_AVISO_UMBRAL_MW
    )
    if cerca_del_umbral and e.categoria == "C":
        avisos.append(Aviso(
            gravedad="atencion",
            titulo="Está justo por encima del umbral de categoría",
            detalle=(
                f"Con {potencia_mw} MW es tipo C. Por debajo de 5 MW sería tipo B y se "
                f"ahorraría seis requisitos: regulación potencia-frecuencia, modo de "
                f"subfrecuencia, modelos de simulación, limitación de rampas, oscilografía "
                f"y tratamiento del neutro. Merece comprobar si compensa."
            ),
            norma="RD 647/2020",
            articulo="art. 8.1",
        ))

    return avisos


def _avisos_de_ventanas(potencia_mw: float, tecnologia: str) -> list:
    """Lo que hoy se puede aprovechar, con su fecha de caducidad si la tiene."""
    avisos = []
    try:
        aplicables = criterios_aplicables(potencia_mw=potencia_mw, tecnologia=tecnologia)
    except ValueError:
        return avisos

    if "distancia_5000" in aplicables:
        c = criterio("distancia_5000")
        avisos.append(Aviso(
            gravedad="ventana",
            titulo="Alcanza el radio de autoconsumo de 5.000 m",
            detalle=(
                f"Puede asociarse a consumos situados a menos de 5.000 m sin restricción "
                f"de ubicación. {c.nota}"
            ),
            norma=c.norma,
            articulo=c.articulo,
        ))

        v = ventana_de_concurso()
        avisos.append(Aviso(
            gravedad="ventana",
            titulo="Ventana de capacidad reservada a concurso",
            detalle=(
                f"{v['que_es']} Se otorga por {v['otorgamiento']} y CADUCA el "
                f"{v['vigente_hasta']}."
            ),
            norma=v["norma"],
            articulo=v["articulo"],
        ))

    return avisos


def dictamen_de(
    comunidad: str, tecnologia: str, potencia_mw: float, tension_kv: float
) -> Dictamen:
    """Todo lo que hay que saber de este proyecto, ordenado por gravedad.

    Revienta si no hay normativa cargada de esa comunidad: un dictamen a medias que
    parezca completo es peor que ninguno.
    """
    ficha = _ficha_de(comunidad)
    # A partir de aquí se trabaja con el nombre canónico: el que entró puede ser una
    # variante, y devolverlo tal cual haría que dos dictámenes de la misma comunidad
    # parecieran de comunidades distintas.
    comunidad = ficha["comunidad"]

    avisos = (
        _avisos_de_suelo(ficha, tecnologia)
        + _avisos_de_suelo_expropiable(comunidad, tecnologia)
        + _avisos_de_red(potencia_mw, tension_kv, tecnologia)
        + _avisos_de_ventanas(potencia_mw, tecnologia)
    )
    avisos.sort(key=lambda a: ORDEN_GRAVEDAD[a.gravedad])

    return Dictamen(
        comunidad=comunidad,
        tecnologia=tecnologia,
        potencia_mw=potencia_mw,
        tension_kv=tension_kv,
        categoria_red=categoria_de(potencia_mw, tension_kv),
        avisos=avisos,
    )
