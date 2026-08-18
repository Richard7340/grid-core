"""Pone el dictamen y la búsqueda al alcance de la mano, desde la terminal.

Un motor que solo se puede llamar desde Python no lo usa nadie. Estos dos comandos son la
diferencia entre tener el conocimiento guardado y poder consultarlo:

    grid dictamen --comunidad "La Rioja" --tecnologia FV --potencia 20 --tension 45
    grid buscar --tecnologia FV --potencia 20 --sin-alertas

Dos cosas que la presentación tiene que respetar, porque si no el informe engaña:

- **Cada línea lleva su norma detrás.** Un aviso sin el artículo que lo respalda no se
  puede defender delante de un inversor ni de un ayuntamiento.
- **Los huecos se ven.** No hay ninguna cifra publicada de lo que cuesta cumplir los
  códigos de red, y eso se dice en la salida. Si no se dijera, alguien leería el silencio
  como un cero.
"""

from collections import Counter

# Las secciones en el orden en que hay que leerlas, con el nombre que dice qué hacer con
# ellas. «Bloqueante» era un nombre malo: lo que estas condiciones piden no es rendirse,
# es ir a mirar el emplazamiento.
SECCIONES = (
    ("bloqueante", "COMPROBAR SOBRE EL TERRENO"),
    ("coste", "CUESTA DINERO"),
    ("atencion", "A TENER EN CUENTA"),
    ("ventana", "SE PUEDE APROVECHAR"),
)

AVISO_SIN_COSTES = (
    "No hay cifra publicada con respaldo de lo que cuesta cumplir los códigos de red: "
    "ni compensación de reactiva, ni certificación, ni centro de control. El hueco es "
    "real y por eso no se rellena."
)


def _envolver(texto: str, ancho: int = 88, sangria: str = "      ") -> str:
    """Parte el detalle en líneas legibles sin romper palabras."""
    palabras, lineas, actual = texto.split(), [], ""
    for palabra in palabras:
        if len(actual) + len(palabra) + 1 > ancho:
            lineas.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    if actual:
        lineas.append(actual)
    return f"\n{sangria}".join(lineas)


def formatear_dictamen(dictamen) -> str:
    """El dictamen en texto, agrupado por lo que hay que hacer con cada aviso."""
    lineas = [
        f"{dictamen.tecnologia} de {dictamen.potencia_mw} MW en {dictamen.comunidad}, "
        f"a {dictamen.tension_kv} kV",
        f"Categoría de red: tipo {dictamen.categoria_red}",
        "",
    ]

    hubo_algo = False
    for gravedad, titulo in SECCIONES:
        avisos = dictamen.por_gravedad(gravedad)
        if not avisos:
            continue
        hubo_algo = True
        lineas.append(f"── {titulo} ({len(avisos)})")
        for a in avisos:
            lineas.append(f"   · {a.titulo}")
            lineas.append(f"      {_envolver(a.detalle)}")
            referencia = f"{a.norma}, {a.articulo}" if a.articulo else a.norma
            lineas.append(f"      → {referencia}")
        lineas.append("")

    if not hubo_algo:
        lineas.append("Sin avisos: nada que señalar para este proyecto.")
        lineas.append("")

    if dictamen.coste_estimado_eur is None:
        lineas.append(f"Nota: {_envolver(AVISO_SIN_COSTES, sangria='      ')}")

    return "\n".join(lineas)


def formatear_resumen_busqueda(resultado) -> str:
    """El resultado de la búsqueda, contando lo que de verdad decide por dónde empezar."""
    res = resultado.resumen()
    limpios = resultado.sin_alertas_juridicas()
    con_alertas = resultado.con_alertas_juridicas()

    total = res["viables"] + res["marginales"] + res["descartados"] + res["sin_determinar"]
    if total == 0:
        return "Ningún nudo cumple los criterios de búsqueda."

    lineas = [
        f"{res['viables']} viables · {res['marginales']} marginales · "
        f"{res['descartados']} descartados · {res['sin_determinar']} sin determinar",
        "",
        f"De los que siguen en juego:",
        f"   {len(limpios)} limpios, sin nada que comprobar sobre el terreno",
        f"   {len(con_alertas)} con algo que comprobar antes de comprometerse",
    ]

    if con_alertas:
        por_comunidad = Counter(
            e.candidato.comunidad for e in con_alertas if e.candidato.comunidad
        )
        lineas.append("")
        lineas.append("Dónde espera más diligencia debida:")
        for comunidad, cuantos in por_comunidad.most_common(5):
            lineas.append(f"   {comunidad:<24} {cuantos:>4} nudos")

    return "\n".join(lineas)


# La consulta de margen por nudo trae capacidad, comunidad y tensión, pero NO superficie
# disponible ni distancia al punto de conexión. Se probó a rellenarlas con ceros para poder
# llamar al filtro técnico y el resultado fue que descartaba los 1.272 nudos: el filtro
# hacía bien su trabajo sobre un dato que nos habíamos inventado. Así que aquí no se
# inventa: se dictamina lo que sí se sabe y se dice en la salida lo que no se ha mirado.
AVISO_SIN_SUELO = (
    "No se ha evaluado superficie disponible ni distancia al punto de conexión: esta "
    "búsqueda mira margen de red y normativa, no el suelo. Para el veredicto técnico "
    "completo hacen falta esos datos por nudo."
)


def dictaminar_nudos(nudos: list, tecnologia: str, potencia_mw: float) -> list:
    """Empareja cada nudo con su dictamen. Devuelve (nudo, dictamen o None).

    Un nudo cuya comunidad no tenga normativa cargada devuelve None en vez de tumbar la
    búsqueda entera: se marca y se sigue.
    """
    from grid_core.analisis.dictamen import dictamen_de

    salida = []
    for nudo in nudos:
        try:
            dictamen = dictamen_de(
                comunidad=nudo["comunidad"], tecnologia=tecnologia,
                potencia_mw=potencia_mw, tension_kv=nudo["tension_kv"],
            )
        except (KeyError, ValueError):
            dictamen = None
        salida.append((nudo, dictamen))
    return salida


def formatear_nudos(dictaminados: list, limite: int = 20, solo_limpios: bool = False) -> str:
    """El listado de nudos, ordenado por margen, diciendo cuánto queda por comprobar."""
    if not dictaminados:
        return "Ningún nudo cumple los criterios de búsqueda."

    def alertas_de(dictamen) -> int | None:
        return len(dictamen.bloqueantes_a_comprobar) if dictamen else None

    limpios = [(n, d) for n, d in dictaminados if alertas_de(d) == 0]
    con_alertas = [(n, d) for n, d in dictaminados if (alertas_de(d) or 0) > 0]
    sin_dictamen = [(n, d) for n, d in dictaminados if d is None]

    lineas = [
        f"{len(dictaminados)} nudos con margen suficiente",
        f"   {len(limpios)} limpios, sin nada que comprobar sobre el terreno",
        f"   {len(con_alertas)} con algo que comprobar antes de comprometerse",
    ]
    if sin_dictamen:
        lineas.append(f"   {len(sin_dictamen)} sin normativa cargada de su comunidad")

    if con_alertas:
        por_comunidad = Counter(n["comunidad"] for n, _ in con_alertas)
        lineas += ["", "Dónde espera más diligencia debida:"]
        lineas += [
            f"   {comunidad:<24} {cuantos:>4} nudos"
            for comunidad, cuantos in por_comunidad.most_common(5)
        ]

    elegidos = limpios if solo_limpios else limpios + con_alertas
    if elegidos:
        elegidos = sorted(elegidos, key=lambda par: -par[0]["margen_mw"])[:limite]
        lineas += ["", f"NUDOS (los {len(elegidos)} de más margen):"]
        for nudo, dictamen in elegidos:
            alertas = alertas_de(dictamen)
            marca = "limpio" if alertas == 0 else f"{alertas} a comprobar"
            tipo = f"tipo {dictamen.categoria_red}" if dictamen else "sin dictamen"
            lineas.append(
                f"   {nudo['nombre']:<28} {nudo['margen_mw']:>7.0f} MW · "
                f"{nudo['comunidad']:<22} · {tipo:<8} · {marca}"
            )

    lineas += ["", f"Nota: {_envolver(AVISO_SIN_SUELO, sangria='      ')}"]
    return "\n".join(lineas)
