"""El canal vectorial que hay detrás de un servicio WMS.

Un WMS devuelve **imágenes**. Con un PNG no se puede calcular qué parte de un anillo de
prospección cae en zona protegida, ni qué superficie queda libre: para eso hace falta la
geometría. Y 102 de los 116 servicios del catálogo son WMS, así que sin resolver esto el
cruce de capas se queda a medias por diseño, no por falta de trabajo.

La buena noticia, comprobada servidor a servidor: casi ninguno es solo-WMS. Detrás hay un
GeoServer, un ArcGIS Server o un MapServer que sí sabe servir vectores, únicamente por
otra URL que nadie tenía apuntada. Cantabria, por ejemplo, devuelve sus montes en
MultiPolygon con 342 vértices en dos décimas de segundo, por una ruta que el catálogo no
registraba.

Aquí solo se **deducen** las URLs candidatas. Comprobar cuál responde es otro paso, con
red, y separarlo permite probar estas reglas sin pedirle nada a nadie.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidata:
    """Una URL donde puede estar el vector, y qué protocolo se espera encontrar allí."""

    url: str
    protocolo: str


def _arcgis_rest(url: str) -> list[Candidata]:
    """ArcGIS publica el WMS en `/services/...` y los vectores en `/rest/services/...`.

    Es la familia más numerosa del catálogo: 38 de los 102 WMS. Se prueban las dos caras
    del mismo servicio, porque un dato puede estar publicado como MapServer, como
    FeatureServer o como ambos, y desde fuera no se sabe cuál.
    """
    # `/MapServer/WMSServer` es la fachada OGC; el servicio de verdad es `/MapServer`.
    base = url.split("?", 1)[0].rstrip("/")
    base = base.removesuffix("/WMSServer").removesuffix("/WFSServer").rstrip("/")
    rest = base.replace("/services/", "/rest/services/", 1)

    candidatas = [Candidata(rest, "ArcGIS-REST")]
    if rest.endswith("/MapServer"):
        candidatas.append(
            Candidata(rest.removesuffix("/MapServer") + "/FeatureServer", "ArcGIS-REST")
        )
    return candidatas


def _geoserver_wfs(url: str) -> list[Candidata]:
    """En GeoServer el WFS cuelga del mismo sitio cambiando la última pieza de la ruta."""
    sin_parametros = url.split("?", 1)[0].rstrip("/")
    for cola in ("/wms", "/ows"):
        if sin_parametros.lower().endswith(cola):
            return [Candidata(sin_parametros[: -len(cola)] + "/wfs", "WFS")]
    return [Candidata(sin_parametros + "/wfs", "WFS")]


def candidatas_vectoriales(url: str) -> list[Candidata]:
    """Dónde puede estar la geometría de un servicio que hoy solo consta como WMS.

    El propio endpoint va SIEMPRE en la lista: GeoServer y MapServer atienden WMS y WFS
    en la misma URL según el parámetro `service`, y las IDEs autonómicas (Andalucía,
    Extremadura, Canarias) van casi todas así. Descartarlas sin probarlas seria dar por
    perdidas veinte capas por no gastar una peticion.
    """
    candidatas: list[Candidata] = []
    familia_conocida = True

    if "/services/" in url and ("MapServer" in url or "FeatureServer" in url):
        candidatas += _arcgis_rest(url)
    elif "/geoserver/" in url.lower():
        candidatas += _geoserver_wfs(url)
    else:
        familia_conocida = False

    # El mismo endpoint, preguntándole por WFS en vez de por WMS.
    candidatas.append(Candidata(url, "WFS"))

    # El comodín `<url>/wfs` solo cuando no se sabe de qué familia es el servidor. Sobre
    # un ArcGIS daría un 404 seguro, y cada candidata cuesta una petición a una máquina
    # que no es nuestra.
    if not familia_conocida:
        candidatas += _geoserver_wfs(url)

    vistas: set[str] = set()
    unicas = []
    for c in candidatas:
        if c.url in vistas:
            continue
        vistas.add(c.url)
        unicas.append(c)
    return unicas


@dataclass(frozen=True)
class ResultadoSondeo:
    """Si esa URL sirve geometría de verdad, y por qué se ha decidido eso."""

    sirve_vectores: bool
    detalle: str


def interpretar_sondeo(protocolo: str, estado: int, cuerpo: bytes) -> ResultadoSondeo:
    """Decide si lo que ha contestado el servidor es un canal vectorial utilizable.

    No basta con mirar el código HTTP. La trampa de varias IDEs españolas es contestar
    **200 con un ServiceException dentro**: para curl es un éxito y para nosotros es un
    canal que no existe. Darlo por bueno dejaría el sistema creyendo que puede cruzar una
    capa que nunca va a poder descargar, y eso se descubriría el día del análisis.
    """
    if estado != 200:
        return ResultadoSondeo(False, f"HTTP {estado}")

    texto = cuerpo[:8000].decode("utf-8", errors="replace")

    if protocolo == "ArcGIS-REST":
        if '"error"' in texto:
            return ResultadoSondeo(False, "el servicio devuelve un error de ArcGIS")
        if '"layers"' in texto or '"featureCollection"' in texto:
            return ResultadoSondeo(True, "ArcGIS con capas declaradas")
        return ResultadoSondeo(False, "responde, pero no declara ninguna capa")

    if "ServiceExceptionReport" in texto or "ExceptionReport" in texto:
        return ResultadoSondeo(False, "excepcion del servicio en una respuesta 200")
    if "WFS_Capabilities" in texto:
        return ResultadoSondeo(True, "WFS con capacidades")
    return ResultadoSondeo(False, "la respuesta no son capacidades WFS")


@dataclass
class ResumenSondeo:
    """Qué se ha averiguado al recorrer el catálogo."""

    sondeados: int = 0
    con_canal: int = 0
    sin_canal: int = 0
    peticiones: int = 0


# Versiones de WFS que se prueban, de la más nueva a la más vieja. Muchos servidores
# autonómicos solo implementan 1.1.0 o 1.0.0: darlos por muertos porque no contestan a
# 2.0.0 es descartar por la version del protocolo un canal que existe y funciona.
VERSIONES_WFS = ("2.0.0", "1.1.0", "1.0.0")


def urls_de_prueba(candidata: Candidata) -> list[str]:
    """Las URLs concretas con las que se comprueba si esa candidata sirve geometría."""
    if candidata.protocolo == "ArcGIS-REST":
        return [f"{candidata.url}?f=json"]

    union = "&" if "?" in candidata.url else "?"
    return [
        f"{candidata.url}{union}service=WFS&request=GetCapabilities&version={v}"
        for v in VERSIONES_WFS
    ]


def _pedir_por_red(url: str, protocolo: str) -> tuple[int, bytes]:
    """Comprueba una candidata, probando cada dialecto hasta que uno conteste."""
    from grid_core.ingesta.descarga import DescargaFallida, descargar

    ultimo = (0, b"sin intentos")
    for prueba in urls_de_prueba(Candidata(url, protocolo)):
        try:
            cuerpo = descargar(prueba)
        except DescargaFallida as error:
            ultimo = (0, str(error).encode())
            continue
        veredicto = interpretar_sondeo(protocolo, 200, cuerpo)
        if veredicto.sirve_vectores:
            return 200, cuerpo
        ultimo = (200, cuerpo)
    return ultimo


def sondear_canales_vectoriales(conn, solo: str | None = None, pedir=None) -> ResumenSondeo:
    """Busca, para cada servicio WMS del catálogo, por dónde sirve geometría.

    Se para en la primera candidata que responde: encontrado el canal bueno, seguir
    probando solo molesta a servidores ajenos sin aprender nada nuevo.
    """
    pedir = pedir or _pedir_por_red
    resumen = ResumenSondeo()

    # Los que ya nacieron vectoriales: su propia URL es el canal, y confirmarlo por red
    # seria gastar una peticion en algo que ya consta. Si no se marcan, el inventario de
    # capas los salta y se pierden justo los servicios que mejor funcionan.
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE capas.servicio SET url_vectorial = url, protocolo_vectorial = protocolo, "
            "vectorial_estado = 'con_canal', "
            "vectorial_detalle = 'el servicio ya publica geometria por su propia URL' "
            "WHERE protocolo IN ('WFS', 'ArcGIS-REST') AND vectorial_estado = 'sin_sondear'"
        )
    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, url FROM capas.servicio "
            "WHERE protocolo = 'WMS' AND (vectorial_estado = 'sin_sondear' OR id = %s) "
            "ORDER BY id",
            (solo,),
        )
        servicios = cur.fetchall()

    for servicio_id, url in servicios:
        resumen.sondeados += 1
        hallado = None
        ultimo = "ninguna candidata respondio"

        for candidata in candidatas_vectoriales(url):
            resumen.peticiones += 1
            estado, cuerpo = pedir(candidata.url, candidata.protocolo)
            veredicto = interpretar_sondeo(candidata.protocolo, estado, cuerpo)
            ultimo = veredicto.detalle
            if veredicto.sirve_vectores:
                hallado = (candidata, veredicto)
                break

        with conn.cursor() as cur:
            if hallado:
                candidata, veredicto = hallado
                resumen.con_canal += 1
                cur.execute(
                    "UPDATE capas.servicio SET url_vectorial = %s, protocolo_vectorial = %s, "
                    "vectorial_estado = 'con_canal', vectorial_detalle = %s, "
                    "vectorial_sondeado_en = now() WHERE id = %s",
                    (candidata.url, candidata.protocolo, veredicto.detalle, servicio_id),
                )
            else:
                resumen.sin_canal += 1
                cur.execute(
                    "UPDATE capas.servicio SET vectorial_estado = 'sin_canal', "
                    "vectorial_detalle = %s, vectorial_sondeado_en = now() WHERE id = %s",
                    (ultimo, servicio_id),
                )
        conn.commit()

    return resumen
