"""La capa 2 del conector: lo que sabe grid-core, en JSON, para la IA de cada usuario.

Aquí no se calcula nada. La lógica de datos vive en el núcleo (`analisis/`, `tramitacion/`,
`red/`) y solo ahí. Esta capa ordena, serializa y devuelve `dict` que atraviesan
`json.dumps` sin excusas.

Su único trabajo propio, y no es pequeño, es que la HONESTIDAD del núcleo sobreviva al
viaje. El núcleo distingue con cuidado entre «no hay restricciones» y «no se ha mirado»,
pero lo hace en prosa, dentro de un aviso largo. Un modelo que lea este JSON se va a fijar
en los campos, no en los párrafos: si `capas_que_tocan` viene vacío y nada más lo matiza,
lo va a leer como terreno libre. Por eso cada respuesta lleva un bloque `cobertura` con
banderas explícitas, además del texto íntegro del núcleo.
"""

from grid_core.analisis.contexto import AVISO_SIN_CAPAS, contexto_de
from grid_core.analisis.dictamen import dictamen_de
from grid_core.analisis.expediente import expediente_de
from grid_core.db import conectar
from grid_core.tramitacion.camino import camino_hasta_rtb


def unir_avisos(*textos: str) -> str:
    """Junta avisos de varias fuentes sin repetir ni una frase.

    Hace falta porque las piezas del núcleo se contienen unas a otras: el expediente ya
    arrastra el aviso del contexto, así que sumarlos tal cual sacaba el mismo párrafo dos
    veces seguidas. Un texto que se repite resta credibilidad a todo lo demás, y quien lo
    lee es justo quien no puede permitirse dudar de estos avisos.

    Se deduplica por frase y no por bloque para que dos avisos que comparten una parte y
    difieren en otra conserven lo suyo. El orden se respeta: el primero que aparece manda.
    """
    vistas: set[str] = set()
    frases: list[str] = []
    for texto in textos:
        for frase in (f.strip() for f in (texto or "").split(". ")):
            if not frase or frase in vistas:
                continue
            vistas.add(frase)
            frases.append(frase.rstrip("."))
    return ". ".join(frases) + ("." if frases else "")


def _cobertura(contexto) -> dict:
    """Qué se ha mirado de verdad, en campos que una máquina no pueda pasar por alto.

    La bandera se decide comparando con la constante del propio núcleo, no reinterpretando
    el texto: si allí cambia el aviso, esto deja de mentir porque deja de coincidir, y el
    test lo caza. Repetir aquí la regla de cuándo hay cobertura sería duplicar lógica de
    datos, que es justo lo que esta capa no debe hacer.
    """
    hay_capas = AVISO_SIN_CAPAS not in contexto.aviso
    return {
        # False significa NO SE HA MIRADO, que no es lo mismo que «sin restricciones».
        "capas_territoriales_consultadas": hay_capas,
        "capas_que_tocan": len(contexto.capas_que_tocan),
        "aviso": unir_avisos(contexto.aviso),
    }


def red_cerca_de(lat: float, lon: float, radio_km: float = 5.0, conn=None) -> dict:
    """Qué red hay alrededor de un punto: nudos alcanzables y su margen del último periodo."""
    contexto = contexto_de(lat, lon, radio_km=radio_km, conn=conn)

    return {
        "consulta": {"lat": lat, "lon": lon, "radio_km": radio_km},
        "comunidad": contexto.comunidad,
        "nudos": contexto.nudos,
        "margen_total_mw": float(contexto.margen_total_mw),
        "capas_que_tocan": contexto.capas_que_tocan,
        "cobertura": _cobertura(contexto),
    }


def _paso(paso) -> dict:
    return {
        "nombre": paso.nombre,
        "ambito": paso.ambito,
        "norma": paso.norma,
        "articulo": paso.articulo,
        "orden": paso.orden,
        "quien_responde": paso.quien_responde,
        "silencio": paso.silencio,
        "plazo_dias_habiles": paso.plazo_dias_habiles,
        "plazo_meses": paso.plazo_meses,
        "entregable": paso.entregable,
    }


def _aviso_juridico(aviso) -> dict:
    return {
        "gravedad": aviso.gravedad,
        "titulo": aviso.titulo,
        "detalle": aviso.detalle,
        "norma": aviso.norma,
        "articulo": aviso.articulo,
        "condicionado_a_ubicacion": aviso.condicionado_a_ubicacion,
    }


def _condiciones(comunidad, tecnologia, potencia_mw, tension_kv) -> tuple[dict | None, str]:
    """El dictamen jurídico del proyecto, si se puede emitir, y si no, por qué no.

    `dictamen_de` levanta excepción cuando no tiene la ficha de la comunidad, y hace bien:
    un dictamen a medias que parezca completo es peor que ninguno. Pero esa decisión del
    núcleo no puede salir por el conector como un error pelado. Se traduce a un «no lo sé»
    con el motivo delante, que es lo que una IA necesita para no rellenar el hueco sola.
    """
    if potencia_mw is None:
        return None, ""
    if tension_kv is None:
        return None, (
            "No se han evaluado las condiciones del código de red: su categoría depende de "
            "la potencia Y de la tensión del punto de conexión, y no se ha indicado la "
            "tensión. Esto no significa que no haya condiciones."
        )

    try:
        dictamen = dictamen_de(
            comunidad=comunidad, tecnologia=tecnologia,
            potencia_mw=potencia_mw, tension_kv=tension_kv,
        )
    except (KeyError, ValueError) as fallo:
        return None, (
            f"No se han podido evaluar las condiciones de {comunidad}: {fallo}. No se ha "
            f"mirado, que no es lo mismo que no haberlas."
        )

    return {
        "comunidad": dictamen.comunidad,
        "categoria_red": dictamen.categoria_red,
        "potencia_mw": float(dictamen.potencia_mw),
        "tension_kv": float(dictamen.tension_kv),
        "hay_bloqueantes": dictamen.hay_bloqueantes,
        "avisos": [_aviso_juridico(a) for a in dictamen.avisos],
        # Se deja explícito para que nadie confunda el hueco con un cero.
        "coste_estimado_eur": dictamen.coste_estimado_eur,
    }, ""


def tramitacion_de(
    comunidad: str,
    tecnologia: str,
    potencia_mw: float | None = None,
    tension_kv: float | None = None,
    cohorte: str = "recientes",
) -> dict:
    """El camino hasta Ready-to-Build: hitos, plazos, topes de caducidad y condiciones.

    `potencia_mw` no la usa el camino, que es el mismo para cualquier tamaño, sino las
    CONDICIONES: la categoría de código de red y buena parte de los avisos autonómicos
    dependen de cuánto se quiere poner. Por eso el camino sale siempre y las condiciones
    solo cuando hay con qué calcularlas, diciendo por qué cuando no.
    """
    camino = camino_hasta_rtb(
        comunidad=comunidad, tecnologia=tecnologia,
        tension_kv=tension_kv, cohorte=cohorte,
    )
    condiciones, aviso_condiciones = _condiciones(
        comunidad, tecnologia, potencia_mw, tension_kv
    )

    avisos = [camino.aviso_de_silencio, camino.aviso_de_topes]
    if not camino.tramo_autonomico_cargado:
        avisos.insert(0, (
            f"NO hay normativa autonómica cargada de {comunidad}: lo que sigue es solo el "
            f"tramo estatal de acceso y conexión. Faltan la autorización ambiental y la "
            f"urbanística, que son las que marcan el calendario real."
        ))
    if aviso_condiciones:
        avisos.insert(0, aviso_condiciones)

    return {
        "comunidad": comunidad,
        "tecnologia": tecnologia,
        "hitos": [_paso(p) for p in camino.hitos],
        "topes_de_caducidad": [
            {
                "nombre": t.nombre,
                "meses_desde_acceso": t.meses_desde_acceso,
                "meses_extendido": t.meses_extendido,
                "articulo": t.articulo,
            }
            for t in camino.topes_de_caducidad
        ],
        "garantia": (
            {
                "concepto": camino.garantia.concepto,
                "tipo": camino.garantia.tipo,
                "articulo": camino.garantia.articulo,
                "importe_eur_kw": camino.garantia.importe_eur_kw,
                "se_ejecuta": camino.garantia.se_ejecuta,
                "se_devuelve": camino.garantia.se_devuelve,
                "cuantia": camino.garantia.cuantia,
            }
            if camino.garantia
            else None
        ),
        "condiciones": condiciones,
        "cobertura": {
            # False significa que solo se ve el tramo estatal, NO que no haya más trámites.
            "tramo_autonomico_cargado": camino.tramo_autonomico_cargado,
            "condiciones_evaluadas": condiciones is not None,
            "aviso": unir_avisos(*avisos),
        },
    }


CAMPOS_PARCELA = (
    "referencia", "municipio", "uso", "construida_m2", "cubierta_m2",
    "restringida_m2", "capas_al_calcular", "restriccion_calculada_en",
)

AVISO_SIN_RESTRICCION_CALCULADA = (
    "La restricción de esta parcela NO se ha calculado todavía: nadie la ha cruzado con "
    "las capas de protección. Por eso no se da superficie aprovechable. La cubierta entera "
    "no es aprovechable por defecto."
)


def ficha_de_parcela(referencia_catastral: str, conn=None) -> dict:
    """Qué sabe el sistema de una parcela concreta: cubierta, restricción y qué queda.

    La superficie aprovechable sale de restar lo protegido a la CUBIERTA, que es el
    polígono, no a la construida, que es lo que declara Catastro y cuenta las plantas.
    Confundirlas duplica la potencia instalable de cualquier nave de dos alturas.

    Y si la restricción no está calculada, no se devuelve aprovechable. Poner ahí la
    cubierta entera sería decirle a alguien que puede construir en un espacio protegido
    porque todavía no habíamos mirado.
    """
    propia = conn is None
    conexion = conectar() if propia else None
    conn = conexion.__enter__() if propia else conn
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {', '.join(CAMPOS_PARCELA)} FROM catastro.edificio "
                f"WHERE referencia = %s",
                (referencia_catastral,),
            )
            fila = cur.fetchone()

            cur.execute("SELECT count(DISTINCT capa) FROM capas.geometria")
            capas_hoy = cur.fetchone()[0]
    finally:
        if propia:
            conexion.__exit__(None, None, None)

    if fila is None:
        return {
            "referencia": referencia_catastral,
            "encontrada": False,
            "cobertura": {
                "aviso": (
                    "No hay ninguna parcela con esa referencia en la base. Puede que el "
                    "Catastro de ese municipio no esté descargado todavía: que no la "
                    "tengamos NO significa que no exista."
                ),
            },
        }

    parcela = dict(zip(CAMPOS_PARCELA, fila))
    cubierta = float(parcela["cubierta_m2"])
    restringida = parcela["restringida_m2"]
    calculada = restringida is not None
    capas_al_calcular = parcela["capas_al_calcular"]

    avisos = []
    if not calculada:
        avisos.append(AVISO_SIN_RESTRICCION_CALCULADA)
    # `capas_al_calcular` existe justo para esto: sin él, un cálculo viejo es
    # indistinguible de uno fresco, y el viejo sabe menos de lo que el sistema sabe ya.
    al_dia = calculada and capas_al_calcular is not None and capas_al_calcular >= capas_hoy
    if calculada and not al_dia:
        avisos.append(
            f"La restricción se calculó contra {capas_al_calcular} capas y hoy hay "
            f"{capas_hoy}: puede haber protecciones que no se tuvieron en cuenta."
        )

    return {
        "referencia": parcela["referencia"],
        "encontrada": True,
        "municipio": parcela["municipio"],
        "uso": parcela["uso"],
        # Lo que declara Catastro, sumando plantas.
        "construida_m2": float(parcela["construida_m2"]) if parcela["construida_m2"] is not None else None,
        # El polígono, que es lo que ve el sol.
        "cubierta_m2": cubierta,
        "restringida_m2": float(restringida) if calculada else None,
        "aprovechable_m2": max(0.0, cubierta - float(restringida)) if calculada else None,
        "cobertura": {
            # False significa que NO SE HA CRUZADO con las capas, no que esté libre.
            "restriccion_calculada": calculada,
            "calculo_al_dia": al_dia,
            "capas_al_calcular": capas_al_calcular,
            "capas_ahora": capas_hoy,
            "calculada_en": (
                parcela["restriccion_calculada_en"].isoformat()
                if parcela["restriccion_calculada_en"] else None
            ),
            "aviso": " ".join(avisos),
        },
    }


def evaluar_punto(
    lat: float,
    lon: float,
    tecnologia: str = "FV",
    potencia_mw: float | None = None,
    radio_km: float = 30.0,
    conn=None,
) -> dict:
    """El expediente completo de un punto: qué hay, cuánto cabe y qué falta para decidir.

    Dos potencias que NO son la misma y que mezclarlas sería caro:

    - `potencia_instalable_mw` es lo que permite el suelo que tenemos cargado. Si no hay
      Catastro de la zona sale cero, y ese cero significa «no lo hemos mirado».
    - `potencia_solicitada_mw` es lo que quiere poner quien pregunta. Es la que manda para
      el dictamen jurídico, porque la categoría de código de red depende del tamaño del
      proyecto, no de lo que cabría.

    El dictamen se pide al núcleo con la potencia solicitada; el propio `contexto_de`
    deduce comunidad y tensión y decide si puede emitirlo. Aquí no se decide nada de eso.

    `conn` se acepta por coherencia con el resto del repo, pero solo llega al contexto:
    `expediente_de` abre su propia conexión y no admite que se le pase una. Se deja dicho
    en vez de aparentar que la comparte.
    """
    expediente = expediente_de(lat, lon, tecnologia=tecnologia, radio_km=radio_km)

    dictamen = None
    if potencia_mw is not None:
        contexto = contexto_de(
            lat, lon, radio_km=radio_km,
            tecnologia=tecnologia, potencia_mw=potencia_mw, conn=conn,
        )
        if contexto.dictamen is not None:
            dictamen = {
                "comunidad": contexto.dictamen.comunidad,
                "categoria_red": contexto.dictamen.categoria_red,
                "potencia_mw": float(contexto.dictamen.potencia_mw),
                "tension_kv": float(contexto.dictamen.tension_kv),
                "hay_bloqueantes": contexto.dictamen.hay_bloqueantes,
                "avisos": [_aviso_juridico(a) for a in contexto.dictamen.avisos],
                "coste_estimado_eur": contexto.dictamen.coste_estimado_eur,
            }

    contexto_base = expediente.contexto
    # `expediente.avisos` YA contiene el aviso del contexto: anteponerlo otra vez sacaba el
    # mismo párrafo dos veces. Se pasa solo el del expediente y `unir_avisos` remata.
    avisos = [expediente.avisos]
    if potencia_mw is not None and dictamen is None:
        avisos.append(
            "No se ha podido emitir dictamen jurídico para la potencia solicitada: hace "
            "falta saber la comunidad y la tensión del punto de conexión, y no se han "
            "podido deducir de los nudos del entorno. No se ha mirado, no es que no haya "
            "condiciones."
        )

    return {
        "consulta": {
            "lat": lat, "lon": lon, "radio_km": radio_km, "tecnologia": tecnologia,
        },
        "comunidad": contexto_base.comunidad,
        "nudos": contexto_base.nudos,
        "margen_total_mw": float(contexto_base.margen_total_mw),
        "capas_que_tocan": contexto_base.capas_que_tocan,
        "superficie_implantable_ha": float(expediente.superficie_implantable_ha),
        "potencia_instalable_mw": float(expediente.potencia_instalable_mw),
        "potencia_solicitada_mw": potencia_mw,
        "ocupacion": float(expediente.ocupacion),
        "merece_la_pena_mirar": expediente.merece_la_pena_mirar,
        "dictamen": dictamen,
        # Deliberadamente None: ver `faltan_para_tir`. Aquí no hay ni un euro inventado.
        "tir": expediente.tir,
        "faltan_para_tir": [dict(h) for h in expediente.faltan_para_tir],
        "cobertura": {
            **_cobertura(contexto_base),
            "municipios_con_catastro": expediente.municipios_mirados,
            # False significa que la superficie sale cero porque NO SE HA MIRADO.
            "superficie_mirada": expediente.municipios_mirados > 0,
            "dictamen_emitido": dictamen is not None,
            "aviso": unir_avisos(*avisos),
        },
    }
