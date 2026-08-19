"""Qué se puede hacer legalmente con cada dato, y con qué cláusula en la mano.

El resto del proyecto persigue un tipo de fallo: el silencioso, el que se ve verde desde
dentro. Este módulo persigue el mismo fallo en su versión jurídica, que es la más cara de
todas porque no se manifiesta en una consulta lenta ni en un número raro: se manifiesta
meses después, en una revocación de licencia o en una reclamación de un tercero.

La plataforma no solo consulta datos. Los transforma y los sirve a terceros por
suscripción, y eso son cosas jurídicamente distintas. La diferencia entre poder y no poder
está escrita en cláusulas concretas, así que aquí **cada permiso viaja con su texto
literal, su referencia dentro del documento y la fecha en que se leyó**. Un «sí se puede»
sin artículo detrás vale lo mismo que una TIR inventada: tiene el aspecto de un dato y es
una opinión.

Y de ahí sale la regla que gobierna el módulo entero: **el silencio no autoriza**. Una
fuente cuya licencia nadie ha leído responde «no consta», nunca «permitido». Es la misma
regla que en las capas territoriales, donde la ausencia de una capa no significa que no
haya restricciones.

Lo que se registra aquí es la CITA, no la interpretación. Cómo se aplica esa cita a la
plataforma es una decisión que se toma leyéndola, y para eso está el literal.
"""

from dataclasses import dataclass, field

from grid_core.calidad.procedencia import FUENTES

# Las materias por las que pregunta el sistema antes de servir un dato a un tercero.
# No son categorías teóricas: son las cuatro formas de meterse en un problema.
MATERIAS = (
    "uso_comercial",
    "redistribucion_original",
    "obra_derivada",
    "atribucion",
    "denominacion",
    "fehaciencia",
    "intensidad_descarga",
    "revocacion",
)


@dataclass(frozen=True)
class Clausula:
    """Un permiso o una prohibición, con el texto que lo sostiene."""

    materia: str
    permitido: str  # si | no | condicionado | no_consta
    referencia: str
    literal: str
    condicion: str = ""


@dataclass(frozen=True)
class Licencia:
    """El documento que rige el uso de una o varias fuentes."""

    clave: str
    nombre: str
    titular: str
    url: str
    consultada_en: str
    # Cubre estas claves de `procedencia.FUENTES`, para que la pregunta por el origen del
    # dato y la pregunta por su licencia se hagan sobre la misma cosa.
    fuentes: tuple
    documento: str = ""
    version: str = ""
    fecha_documento: str = ""
    # Solo se marca cuando alguien ha leído el TEXTO OFICIAL, no un resumen de un tercero.
    verificada: bool = False
    clausulas: tuple = field(default_factory=tuple)
    # Haber leído el texto y entender sus consecuencias no son lo mismo. Cuando el propio
    # documento deja una duda que no se resuelve releyéndolo (porque depende de otra norma,
    # o de un criterio que solo puede dar el titular), se registra aquí en vez de resolverla
    # por mi cuenta y presentar el resultado como si estuviera cerrado.
    cuestiones_abiertas: tuple = field(default_factory=tuple)


@dataclass
class Respuesta:
    """Lo que se responde a «¿puedo hacer esto con este dato?»."""

    fuente: str
    materia: str
    permitido: str
    literal: str = ""
    referencia: str = ""
    condicion: str = ""
    licencia: str = ""
    aviso: str = ""


CATASTRO = Licencia(
    clave="catastro_inspire",
    nombre="Licencia de acceso y uso de los servicios y conjuntos de datos INSPIRE",
    titular="Dirección General del Catastro",
    documento="Licencia de acceso y uso de los servicios y conjuntos de datos INSPIRE de "
              "la Dirección General del Catastro (Parcela Catastral, Direcciones, Edificios)",
    version="1.0",
    fecha_documento="2016-07-01",
    url="https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf",
    consultada_en="2026-08-19",
    verificada=True,
    fuentes=("edificios_catastro",),
    clausulas=(
        Clausula(
            materia="uso_comercial",
            permitido="condicionado",
            condicion="Solo sobre información previamente transformada por el interesado",
            referencia="Requisitos de uso público y difusión de la información suministrada, apartado 1",
            literal=(
                "Se autoriza el uso público, incluido el comercial, de la información "
                "catastral que haya sido sometida a cualquier proceso previo de "
                "transformación en los términos establecidos en el artículo 21 del texto "
                "refundido de la Ley de Propiedad Intelectual, aprobado por Real Decreto "
                "Legislativo 1/1996, de 12 de abril."
            ),
        ),
        Clausula(
            materia="redistribucion_original",
            permitido="no",
            referencia="Requisitos de uso público y difusión de la información suministrada, apartado 1",
            literal=(
                "En consecuencia, no se autoriza la difusión, distribución o "
                "comercialización de la información original suministrada, que no puede "
                "ser difundida por Internet ni por ningún otro medio sin su previa "
                "transformación."
            ),
        ),
        Clausula(
            materia="obra_derivada",
            permitido="condicionado",
            condicion=(
                "Debe dar lugar a una obra diferente; no puede alterar el contenido ni "
                "desnaturalizar el sentido de la información catastral"
            ),
            referencia="Requisitos de uso público y difusión de la información suministrada, apartado 1",
            literal=(
                "Sólo existirá transformación de la información catastral si su "
                "traducción, adaptación o cualquier otra modificación en su forma da lugar "
                "a una obra diferente, cuyos derechos de propiedad intelectual "
                "corresponderán al autor de la obra transformada."
            ),
        ),
        Clausula(
            materia="denominacion",
            permitido="no",
            condicion="Los productos derivados no pueden presentarse como si fueran del Catastro",
            referencia="Requisitos de uso público y difusión de la información suministrada, apartado 3",
            literal=(
                "Se entenderá que los nuevos productos o servicios generados suplantan a "
                "los ofrecidos por la Dirección General del Catastro si se identifican "
                "como \"cartografía catastral\", \"información catastral\", o términos "
                "equivalentes que puedan inducir a confusión."
            ),
        ),
        Clausula(
            materia="fehaciencia",
            permitido="no",
            condicion="Hay que advertirlo a quien reciba el dato",
            referencia="Requisitos de uso público y difusión de la información suministrada, apartado 3",
            literal=(
                "La información distribuida a terceros por el interesado carecerá de "
                "fehaciencia respecto de las circunstancias físicas, jurídicas o "
                "económicas de los inmuebles inscritos en el Catastro."
            ),
        ),
        Clausula(
            materia="intensidad_descarga",
            permitido="condicionado",
            condicion="El servicio se suspende si la intensidad perjudica al resto de usuarios",
            referencia="Suspensión del servicio",
            literal=(
                "Igualmente se podrá suspender el servicio a cualquier usuario, durante el "
                "proceso de descarga o durante el acceso a los servicios web, cuando se "
                "detecte que su intensidad, frecuencia o cualquier otra circunstancia "
                "sobrevenida vayan en detrimento del rendimiento de los accesos del resto "
                "de usuarios, o de la calidad o seguridad del servicio."
            ),
        ),
        Clausula(
            materia="revocacion",
            permitido="no_consta",
            condicion="Un uso inadecuado revoca la licencia y abre responsabilidades",
            referencia="Supuestos de revocación de la licencia",
            literal=(
                "Procederá la revocación de la licencia previamente otorgada cuando con "
                "posterioridad a la entrega se descubra un uso inadecuado, procediéndose "
                "en este caso a la determinación de responsabilidades en los términos "
                "previstos en el artículo 78 del RD 417/2006."
            ),
        ),
    ),
)


MITECO = Licencia(
    clave="miteco_aviso_legal",
    nombre="Aviso legal del Ministerio para la Transición Ecológica",
    titular="Ministerio para la Transición Ecológica y el Reto Demográfico",
    documento="Aviso legal del portal www.miteco.gob.es",
    url="https://www.miteco.gob.es/es/atencion-al-ciudadano/aviso-legal.html",
    consultada_en="2026-08-19",
    verificada=True,
    fuentes=("capas_territoriales",),
    clausulas=(
        Clausula(
            materia="redistribucion_original",
            permitido="condicionado",
            condicion="Se debe citar la fuente de los documentos reutilizados",
            referencia="Aviso legal, párrafo sobre contenidos y reutilización",
            literal=(
                "Esta información puede ser utilizada en parte o en su integridad, sin "
                "necesidad de autorización expresa, siempre que se cite la fuente de los "
                "documentos objeto de la reutilización."
            ),
        ),
        Clausula(
            materia="uso_comercial",
            permitido="condicionado",
            condicion="Citando la fuente; el aviso no distingue entre uso comercial y no comercial",
            referencia="Aviso legal, párrafo sobre contenidos y reutilización",
            literal=(
                "Esta información puede ser utilizada en parte o en su integridad, sin "
                "necesidad de autorización expresa, siempre que se cite la fuente de los "
                "documentos objeto de la reutilización."
            ),
        ),
        Clausula(
            materia="atribucion",
            permitido="condicionado",
            condicion="Obligatoria: citar el Ministerio como fuente",
            referencia="Aviso legal, párrafo sobre contenidos y reutilización",
            literal="siempre que se cite la fuente de los documentos objeto de la reutilización",
        ),
        Clausula(
            materia="obra_derivada",
            permitido="condicionado",
            condicion=(
                "Prohibido alterar el diseño o los contenidos DEL PORTAL, y prohibido el "
                "acceso al portal con contraprestación"
            ),
            referencia="Aviso legal, párrafo sobre framings",
            literal=(
                "Se prohíbe expresamente la realización de 'framings' o la utilización por "
                "parte de terceros de cualquier mecanismo que alteren el diseño o "
                "contenidos del Portal o el acceso al mismo con contraprestación."
            ),
        ),
    ),
    cuestiones_abiertas=(
        {
            "asunto": "Alcance de la prohibición de «acceso con contraprestación»",
            "por_que": (
                "El aviso prohíbe cobrar por el acceso AL PORTAL. Leído literalmente no "
                "alcanza a un producto derivado de pago que use sus capas citando la "
                "fuente, pero la frase es lo bastante amplia como para no darlo por hecho."
            ),
            "preguntar_a": "Ministerio para la Transición Ecológica (unidad de información)",
        },
    ),
)


RED_ELECTRICA = Licencia(
    clave="ree_aviso_legal",
    nombre="Aviso legal de Red Eléctrica",
    titular="Red Eléctrica de España (Redeia)",
    documento="Aviso legal del sitio www.ree.es",
    url="https://www.ree.es/es/aviso-legal",
    consultada_en="2026-08-19",
    verificada=True,
    fuentes=("capacidad_rdt",),
    clausulas=(
        Clausula(
            materia="uso_comercial",
            permitido="no",
            condicion="El aviso solo autoriza fines informativos",
            referencia="Aviso legal, uso de los contenidos",
            literal=(
                "El usuario podrá visualizar y obtener una copia privada temporal de los "
                "contenidos para su exclusivo uso personal y privado en sus sistemas "
                "informáticos (software y hardware) publicarlo en su página web o crear "
                "materiales corporativos o académicos siempre que sea con fines "
                "informativos y no con finalidad comercial."
            ),
        ),
        Clausula(
            materia="atribucion",
            permitido="condicionado",
            condicion="Obligatoria, junto con la fecha de última actualización",
            referencia="Aviso legal, condiciones de uso de los contenidos",
            literal=(
                "Mencionar de forma clara y explícita a la Sociedad como fuente de la "
                "información y de los datos."
            ),
        ),
        Clausula(
            materia="obra_derivada",
            permitido="no",
            condicion="Requiere autorización escrita",
            referencia="Aviso legal, propiedad intelectual",
            literal=(
                "Toda la información contenida en nuestro Sitio (en adelante, cualquier "
                "información como, a título enunciativo, informes, textos, imagen, diseño "
                "gráfico, archivo multimedia, fotografía, código informático, bases de "
                "datos, etc.), así como los nombres comerciales, marcas y signos "
                "distintivos utilizados, son titularidad de la Sociedad o le han sido "
                "debidamente licenciados por terceros para su incorporación en el Sitio."
            ),
        ),
    ),
    cuestiones_abiertas=(
        {
            "asunto": (
                "Si el aviso legal de la web alcanza a la capacidad de acceso, que se "
                "publica por MANDATO NORMATIVO y no como contenido editorial"
            ),
            "por_que": (
                "El artículo 5.4 del RD 1183/2020 obliga a que las plataformas permitan "
                "conocer la capacidad existente en cada nudo «de acuerdo con los criterios "
                "que establezca en su circular la Comisión Nacional de los Mercados y la "
                "Competencia». Una publicación obligada por norma y el contenido editorial "
                "de una web corporativa pueden no compartir régimen, pero el aviso legal "
                "no distingue y yo no puedo resolverlo leyéndolo otra vez."
            ),
            "preguntar_a": "CNMC y Red Eléctrica (consultasios@ree.es)",
        },
    ),
)


# El texto de las normas no está licenciado: está EXCLUIDO del régimen de propiedad
# intelectual. No es un permiso que alguien concede y puede revocar, es que el objeto no
# entra en la ley. Por eso se registra igual que una licencia (para que la pregunta se
# responda igual) pero conviene no confundirlo con una: aquí no hay titular que pueda
# cambiar de opinión.
NORMATIVA = Licencia(
    clave="trlpi_art13_exclusion",
    nombre="Exclusión legal del artículo 13 TRLPI (las normas no son objeto de propiedad intelectual)",
    titular="No hay titular: la ley excluye estos textos del objeto de propiedad intelectual",
    documento="Real Decreto Legislativo 1/1996, texto refundido de la Ley de Propiedad Intelectual",
    fecha_documento="1996-04-12",
    url="https://www.boe.es/buscar/act.php?id=BOE-A-1996-8930",
    consultada_en="2026-08-19",
    verificada=True,
    fuentes=(
        "normativa_autonomica",
        "codigos_red",
        "expropiacion",
        "autoconsumo",
        "comunidades_energeticas",
    ),
    clausulas=(
        Clausula(
            materia="uso_comercial",
            permitido="si",
            referencia="Artículo 13 TRLPI",
            literal=(
                "No son objeto de propiedad intelectual las disposiciones legales o "
                "reglamentarias y sus correspondientes proyectos, las resoluciones de los "
                "órganos jurisdiccionales y los actos, acuerdos, deliberaciones y "
                "dictámenes de los organismos públicos, así como las traducciones "
                "oficiales de todos los textos anteriores."
            ),
        ),
        Clausula(
            materia="redistribucion_original",
            permitido="si",
            referencia="Artículo 13 TRLPI",
            literal=(
                "No son objeto de propiedad intelectual las disposiciones legales o "
                "reglamentarias y sus correspondientes proyectos, las resoluciones de los "
                "órganos jurisdiccionales y los actos, acuerdos, deliberaciones y "
                "dictámenes de los organismos públicos, así como las traducciones "
                "oficiales de todos los textos anteriores."
            ),
        ),
        Clausula(
            materia="obra_derivada",
            permitido="si",
            condicion=(
                "La selección y estructuración propias SÍ generan derecho sui generis, "
                "pero a favor de quien las hace, no en contra"
            ),
            referencia="Artículo 13 TRLPI",
            literal=(
                "No son objeto de propiedad intelectual las disposiciones legales o "
                "reglamentarias y sus correspondientes proyectos..."
            ),
        ),
        Clausula(
            materia="atribucion",
            permitido="no_consta",
            condicion=(
                "La ley no la exige para el texto normativo, pero citar norma y artículo "
                "es lo que hace el dato contrastable y es la práctica del proyecto"
            ),
            referencia="Artículo 13 TRLPI (no regula atribución)",
            literal="El artículo 13 no impone obligación de cita para los textos excluidos.",
        ),
    ),
)


# Condiciones que REE comunica al emitir el token de la API de e·sios. No están en una
# página pública: llegan por correo con el token, y por eso se transcriben aquí literalmente.
# Son bastante más concretas que el aviso legal general del sitio, y sobre todo NO prohíben
# publicar aplicaciones con sus datos: las regulan.
ESIOS_API = Licencia(
    clave="esios_api_token",
    nombre="Condiciones de uso del token de la API de e·sios",
    titular="Red Eléctrica de España (Sistema de Información del Operador del Sistema)",
    documento=(
        "Correo de concesión del token personal de la API de e·sios, recibido el "
        "2026-08-19 desde consultasios@ree.es. No hay versión pública de estas condiciones."
    ),
    fecha_documento="2026-08-19",
    url="https://www.esios.ree.es/es",
    consultada_en="2026-08-19",
    verificada=True,
    # Todavía no cubre ninguna fuente: el token acaba de llegar y no hay ingestor de
    # e·sios. Se lee y se registra ANTES de usar la API, que es el orden correcto, pero
    # sin apuntarla a un dato inexistente para no inflar la cobertura.
    fuentes=(),
    clausulas=(
        Clausula(
            materia="redistribucion_original",
            permitido="condicionado",
            condicion=(
                "Hay que servir los datos desde servidor propio: las aplicaciones públicas "
                "no pueden apuntar a los sistemas de REE"
            ),
            referencia="Correo de concesión del token, condición 1",
            literal=(
                "Si va a dar acceso público a los proyectos desarrollados por Vd. "
                "(aplicaciones, páginas web, scripts…) que utilizan datos recuperados de "
                "la API de e·sios, debe llevarse la información que devuelve la API a un "
                "servidor de su propiedad, de tal forma que esas aplicaciones, páginas o "
                "scripts accedan a los datos almacenados en su servidor y no a los "
                "sistemas de REE."
            ),
        ),
        Clausula(
            materia="cesion_del_token",
            permitido="no",
            condicion="El token es personal del solicitante; cada persona pide el suyo",
            referencia="Correo de concesión del token, encabezado",
            literal="Este token se emite para uso personal del solicitante.",
        ),
        Clausula(
            materia="intensidad_descarga",
            permitido="condicionado",
            condicion=(
                "Prohibidas las peticiones masivas, redundantes o innecesarias: no volver "
                "a pedir lo ya descargado ni lo que se sabe que no ha cambiado"
            ),
            referencia="Correo de concesión del token, condición 2",
            literal=(
                "Uso responsable de la API: no realice peticiones masivas, redundantes o "
                "innecesarias, tal como información ya descargada con anterioridad o "
                "información que se sabe que no se ha modificado, así como peticiones a "
                "indicadores inexistentes."
            ),
        ),
    ),
    cuestiones_abiertas=(
        {
            "asunto": (
                "Qué alcance tiene «uso personal del solicitante»: si limita a quién se "
                "cede el token o también a que el uso no sea comercial"
            ),
            "por_que": (
                "Las dos lecturas caben en la frase. La condición siguiente contempla "
                "expresamente publicar aplicaciones con estos datos, lo que encaja mal con "
                "una prohibición de uso comercial, pero eso es una lectura mía y no una "
                "respuesta de REE. Conviene preguntarlo por escrito antes de cobrar por "
                "nada que los incluya."
            ),
            "preguntar_a": "consultasios@ree.es",
        },
    ),
)


DISTRIBUIDORAS = Licencia(
    clave="edistribucion_aviso_legal",
    nombre="Aviso legal de e-distribución (Endesa)",
    titular="e-distribución Redes Digitales",
    documento="Aviso legal del sitio www.edistribucion.com",
    url="https://www.edistribucion.com/es/aviso-legal.html",
    consultada_en="2026-08-19",
    verificada=True,
    fuentes=("capacidad_rdd",),
    clausulas=(
        Clausula(
            materia="uso_comercial",
            permitido="no",
            referencia="Aviso legal, usos prohibidos",
            literal=(
                "no se encuentra autorizado para emplear la información contenida en la "
                "Web con fines de venta directa o con cualquier otra clase de finalidad "
                "comercial"
            ),
        ),
        Clausula(
            materia="redistribucion_original",
            permitido="no",
            condicion="Solo se permite reproducción privada para uso exclusivo propio",
            referencia="Aviso legal, propiedad intelectual",
            literal=(
                "e-distribución no cede total ni parcialmente, ni concede licencia o "
                "autorización alguna sobre sus derechos de propiedad intelectual."
            ),
        ),
    ),
    cuestiones_abiertas=(
        {
            "asunto": (
                "Misma duda que con Red Eléctrica: si el aviso legal de la web alcanza a "
                "la capacidad de acceso publicada por obligación regulatoria"
            ),
            "por_que": (
                "Las cinco distribuidoras publican la capacidad porque el artículo 5.4 del "
                "RD 1183/2020 y la circular de la CNMC se lo imponen, no por decisión "
                "editorial. El aviso legal de su web no distingue entre ambas cosas."
            ),
            "preguntar_a": "CNMC (es quien fija los criterios de publicación)",
        },
        {
            "asunto": "Los avisos legales de i-DE, UFD, Viesgo y EDP siguen SIN comprobar",
            "por_que": (
                "i-DE respondió 503 al intentar leerlo. Se registra el de e-distribución "
                "porque es el que se pudo leer, y NO se extiende a las demás por parecido: "
                "cada titular puede haber escrito otra cosa."
            ),
            "preguntar_a": "Cada distribuidora, leyendo su propio aviso legal",
        },
    ),
)


LICENCIAS: tuple = (
    CATASTRO, MITECO, RED_ELECTRICA, ESIOS_API, NORMATIVA, DISTRIBUIDORAS,
)


def _licencia_por_fuente() -> dict:
    return {f: lic for lic in LICENCIAS for f in lic.fuentes}


def licencia_de(fuente: str) -> Licencia | None:
    """La licencia que cubre esa fuente, o None si no hay ninguna registrada."""
    return _licencia_por_fuente().get(fuente)


def puedo(fuente: str, materia: str) -> Respuesta:
    """¿Se puede hacer esto con este dato, y en virtud de qué cláusula?

    Nunca devuelve «sí» por defecto. Si la fuente no tiene licencia registrada, o la
    licencia no dice nada de esa materia, la respuesta es «no consta» acompañada de un
    aviso que explica qué significa. Sin ese aviso, un hueco se leería como una vía libre,
    que es justo el fallo silencioso que este proyecto lleva persiguiendo desde el principio.
    """
    lic = licencia_de(fuente)
    if lic is None:
        return Respuesta(
            fuente=fuente, materia=materia, permitido="no_consta",
            aviso=(
                f"NO hay licencia registrada para «{fuente}». Esto NO significa que se "
                f"pueda usar libremente: significa que nadie lo ha comprobado todavía."
            ),
        )

    for clausula in lic.clausulas:
        if clausula.materia == materia:
            aviso = f"Según {lic.nombre} ({lic.titular}), leída el {lic.consultada_en}."
            # La duda viaja pegada al permiso. Si viviera en un informe aparte, quien lea
            # «no autorizado» o «autorizado» daría el asunto por cerrado sin enterarse de
            # que hay una pregunta sin respuesta debajo.
            if lic.cuestiones_abiertas:
                aviso += (
                    f" ATENCIÓN: queda una cuestión ABIERTA sobre esta licencia — "
                    f"{lic.cuestiones_abiertas[0]['asunto']}. Preguntar a "
                    f"{lic.cuestiones_abiertas[0]['preguntar_a']}."
                )
            return Respuesta(
                fuente=fuente, materia=materia, permitido=clausula.permitido,
                literal=clausula.literal, referencia=clausula.referencia,
                condicion=clausula.condicion, licencia=lic.clave, aviso=aviso,
            )

    return Respuesta(
        fuente=fuente, materia=materia, permitido="no_consta", licencia=lic.clave,
        aviso=(
            f"La licencia de «{fuente}» NO dice nada sobre «{materia}». El silencio de una "
            f"licencia no autoriza: hay que preguntarle al titular ({lic.titular})."
        ),
    )


def fuentes_sin_licencia() -> list:
    """Las fuentes del sistema cuya licencia todavía no ha leído nadie.

    Es la lista de deberes pendientes, y sale del sistema en vez de vivir en la cabeza de
    quien lo montó: así no se olvida al crecer el catálogo de fuentes.
    """
    cubiertas = {f for lic in LICENCIAS if lic.verificada for f in lic.fuentes}
    return sorted(f.clave for f in FUENTES if f.clave not in cubiertas)


def cuestiones_abiertas() -> list:
    """Lo que sigue sin resolverse aunque el texto esté leído.

    Se separa a propósito de `fuentes_sin_licencia`: no es lo mismo no haber mirado que
    haber mirado y toparse con una pregunta que el documento no responde. La segunda es
    más peligrosa, porque el trabajo parece hecho.
    """
    return [
        {**cuestion, "licencia": lic.clave, "titular": lic.titular}
        for lic in LICENCIAS
        for cuestion in lic.cuestiones_abiertas
    ]


@dataclass
class ResumenLicencias:
    licencias: int = 0
    clausulas: int = 0
    fuentes: int = 0
    cuestiones: int = 0
    sin_licencia: int = 0


def cargar_licencias(conn) -> ResumenLicencias:
    """Vuelca las licencias y sus cláusulas a la base.

    Viven también en la base, y no solo en el código, porque la pregunta «¿de qué licencia
    cuelga este dato?» la hará el conector desde una consulta, junto al dato mismo, y no
    importando un módulo de Python.
    """
    resumen = ResumenLicencias()
    with conn.cursor() as cur:
        for lic in LICENCIAS:
            cur.execute(
                """
                INSERT INTO licencia.licencia
                    (clave, nombre, titular, documento, version, fecha_documento,
                     url, consultada_en, verificada)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (clave) DO UPDATE SET
                    nombre = excluded.nombre, titular = excluded.titular,
                    documento = excluded.documento, version = excluded.version,
                    fecha_documento = excluded.fecha_documento, url = excluded.url,
                    consultada_en = excluded.consultada_en,
                    verificada = excluded.verificada
                """,
                (lic.clave, lic.nombre, lic.titular, lic.documento or None,
                 lic.version or None, lic.fecha_documento or None, lic.url,
                 lic.consultada_en, lic.verificada),
            )
            resumen.licencias += 1

            # Se borran las cláusulas de esa licencia antes de reinsertarlas: si una
            # cláusula desaparece del documento oficial, tiene que desaparecer de la base.
            # Conservarla sería sostener un permiso con un texto que ya no existe.
            cur.execute("DELETE FROM licencia.clausula WHERE licencia = %s", (lic.clave,))
            for c in lic.clausulas:
                cur.execute(
                    """
                    INSERT INTO licencia.clausula
                        (licencia, materia, permitido, condicion, referencia, literal)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (lic.clave, c.materia, c.permitido, c.condicion or None,
                     c.referencia, c.literal),
                )
                resumen.clausulas += 1

            # Las dudas se reinsertan igual que las cláusulas, pero conservando cuáles se
            # dieron ya por resueltas: perder esa marca obligaría a volver a preguntar lo
            # que alguien ya se molestó en aclarar.
            for cuestion in lic.cuestiones_abiertas:
                cur.execute(
                    """
                    INSERT INTO licencia.cuestion (licencia, asunto, por_que, preguntar_a)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (licencia, asunto) DO UPDATE SET
                        por_que = excluded.por_que,
                        preguntar_a = excluded.preguntar_a
                    """,
                    (lic.clave, cuestion["asunto"], cuestion["por_que"],
                     cuestion["preguntar_a"]),
                )
                resumen.cuestiones += 1

            for fuente in lic.fuentes:
                cur.execute(
                    """
                    INSERT INTO licencia.fuente (fuente, licencia) VALUES (%s, %s)
                    ON CONFLICT (fuente) DO UPDATE SET licencia = excluded.licencia
                    """,
                    (fuente, lic.clave),
                )
                resumen.fuentes += 1

    resumen.sin_licencia = len(fuentes_sin_licencia())
    return resumen
