"""El camino entero de un proyecto: del aval a poder construir.

El sistema sabía dos cosas por separado: el acceso y conexión (estatal, RD 1183/2020) y la
autorización (autonómica). Un promotor no vive esa separación: vive una sola secuencia que
empieza depositando una garantía y termina pudiendo construir.

Dos distinciones gobiernan el módulo, y las dos vienen de leer las normas:

- **El acceso da plazos en días HÁBILES** (DA 2ª del RD 1183/2020), con el calendario de la
  comunidad y el municipio de la sede del gestor o del solicitante según a quién obligue el
  plazo. Convertirlos a naturales con un factor fijo daría fechas falsas, así que no se
  convierten: se muestran como son y se dice que lo son.

- **Los hitos hasta RtB no son plazos de tramitación: son TOPES DE CADUCIDAD.** El RDL
  23/2020 no dice cuánto se tarda, dice cuándo caduca el permiso si no has llegado. Un
  proyecto puede tardar mucho menos; uno que los incumpla pierde el permiso y el aval de
  forma automática. Presentarlos como plazos sería falsear la norma y, peor, tranquilizar
  a quien va tarde.

Y un aviso que va dentro del resultado porque es el malentendido más caro del
procedimiento: **el silencio del gestor no otorga el permiso.**
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from grid_core.tramitacion.carga import CARPETA_NORMATIVA, fichas, hitos_de_ficha

FICHERO_ACCESO = CARPETA_NORMATIVA.parent / "acceso_conexion.json"

TENSION_TRANSPORTE_KV = 220.0

AVISO_SILENCIO = (
    "El silencio del gestor de red NO otorga el permiso. Solo hay silencio positivo en la "
    "admisión a trámite (arts. 10.3 y 10.6 del RD 1183/2020). Si el gestor incumple el "
    "plazo de la propuesta previa o de la emisión de permisos no hay acto presunto: la "
    "única vía es el conflicto ante la CNMC, y hay que plantearlo en el plazo máximo de "
    "UN MES desde que se conoce el hecho que lo motiva."
)

AVISO_TOPES = (
    "Los hitos del RDL 23/2020 son TOPES DE CADUCIDAD, no plazos de tramitación: dicen "
    "cuándo caduca el permiso si no se ha llegado, no cuánto se tarda. Su incumplimiento "
    "supone la caducidad automática y la ejecución inmediata de las garantías."
)


@dataclass
class PasoDelCamino:
    nombre: str
    ambito: str  # acceso_conexion | autonomico
    norma: str
    articulo: str
    orden: int
    quien_responde: str = ""
    silencio: str = ""
    plazo_dias_habiles: int | None = None
    plazo_meses: int | None = None
    entregable: str = ""


@dataclass
class TopeDeCaducidad:
    nombre: str
    meses_desde_acceso: int
    articulo: str
    es_tope_de_caducidad: bool = True
    meses_extendido: int | None = None


@dataclass
class Garantia:
    concepto: str
    tipo: str  # aval | pago_mensual | anticipo | penalizacion
    articulo: str
    importe_eur_kw: float | None = None
    se_ejecuta: str = ""
    se_devuelve: str = ""
    cuantia: str = ""


@dataclass
class Camino:
    comunidad: str
    tecnologia: str
    hitos: list[PasoDelCamino] = field(default_factory=list)
    topes_de_caducidad: list[TopeDeCaducidad] = field(default_factory=list)
    garantia: Garantia | None = None
    tramo_autonomico_cargado: bool = False
    aviso_de_silencio: str = AVISO_SILENCIO
    aviso_de_topes: str = AVISO_TOPES


def _ficha_de_acceso() -> dict:
    return json.loads(FICHERO_ACCESO.read_text(encoding="utf-8"))


def _titulo(ficha: dict, clave: str) -> str:
    for norma in ficha["normas"]:
        if norma["clave"] == clave:
            return norma["titulo"]
    raise KeyError(f"no existe la norma '{clave}' en la ficha de acceso y conexión")


def _aplica_por_tension(hito: dict, tension_kv: float | None) -> bool:
    """Los plazos de propuesta previa dependen de dónde se conecta la instalación."""
    if hito["aplica_red"] == "ambos":
        return True
    if tension_kv is None:
        # Sin saber la tensión no se puede elegir camino: se muestran todos y que el
        # promotor vea cuál le toca, en vez de elegirle uno por defecto.
        return True

    en_transporte = tension_kv >= TENSION_TRANSPORTE_KV
    if hito["aplica_red"] == "transporte":
        return en_transporte
    if en_transporte:
        return False

    minimo = hito.get("tension_min_kv")
    maximo = hito.get("tension_max_kv")
    if minimo is not None and tension_kv < minimo:
        return False
    if maximo is not None and tension_kv >= maximo:
        return False
    return True


def _garantia_de(ficha: dict, tecnologia: str) -> Garantia | None:
    for g in ficha["garantias"]:
        if tecnologia in g.get("aplica_a", []):
            return Garantia(
                concepto=g["concepto"],
                tipo=g["tipo"],
                articulo=g["articulo"],
                importe_eur_kw=g.get("importe_eur_kw"),
                se_ejecuta=g.get("se_ejecuta", ""),
                se_devuelve=g.get("se_devuelve", ""),
                cuantia=g.get("cuantia", ""),
            )
    return None


def camino_hasta_rtb(
    comunidad: str,
    tecnologia: str,
    tension_kv: float | None = None,
    cohorte: str = "recientes",
) -> Camino:
    """La secuencia completa: acceso y conexión estatal más tramitación autonómica.

    El tramo estatal se conoce siempre, aunque no tengamos cargada la legislación de esa
    comunidad: el acceso lo regula el mismo real decreto en toda España.
    """
    ficha = _ficha_de_acceso()

    pasos = [
        PasoDelCamino(
            nombre=h["nombre"],
            ambito="acceso_conexion",
            norma=_titulo(ficha, h["norma"]),
            articulo=h["articulo"],
            orden=h["orden"],
            quien_responde=h.get("quien_responde", ""),
            silencio=h.get("silencio", ""),
            plazo_dias_habiles=h.get("plazo_dias_habiles"),
            plazo_meses=h.get("plazo_meses"),
            entregable=h.get("entregable", ""),
        )
        for h in ficha["hitos"]
        if _aplica_por_tension(h, tension_kv)
    ]

    # El tramo autonómico va después del estatal: se le desplaza el orden para que la
    # secuencia se lea de corrido en vez de mezclar dos numeraciones distintas.
    desplazamiento = max((p.orden for p in pasos if p.orden < 99), default=0) + 1
    autonomicos = [
        h for f in fichas() if f["comunidad"] == comunidad for h in hitos_de_ficha(f)
    ]
    for hito in autonomicos:
        if hito.aplica_a and tecnologia not in hito.aplica_a:
            continue
        pasos.append(
            PasoDelCamino(
                nombre=hito.nombre,
                ambito="autonomico",
                norma=hito.norma,
                articulo=hito.articulo,
                orden=desplazamiento + hito.orden,
                silencio=hito.silencio,
                plazo_meses=hito.plazo_legal_meses,
                entregable="; ".join(e.descripcion for e in hito.entregables),
            )
        )

    topes = [
        TopeDeCaducidad(
            nombre=t["nombre"],
            meses_desde_acceso=(
                t["meses_cohorte_antigua"]
                if cohorte == "antiguos" and "meses_cohorte_antigua" in t
                else t["meses_desde_acceso"]
            ),
            articulo=t["articulo"],
            meses_extendido=t.get("meses_extendido"),
        )
        for t in ficha["hitos_hasta_rtb"]
    ]

    return Camino(
        comunidad=comunidad,
        tecnologia=tecnologia,
        hitos=sorted(pasos, key=lambda p: p.orden),
        topes_de_caducidad=topes,
        garantia=_garantia_de(ficha, tecnologia),
        tramo_autonomico_cargado=bool(autonomicos),
    )
