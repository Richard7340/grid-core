"""El catálogo de lo que el motor sabe mirar, y de qué está cargado de verdad.

Sin esto no se puede configurar nada, porque nadie sabe qué hay para elegir. Es la pieza
que convierte el motor en algo parecido a PVSyst: se entra, se ven todas las variables que
intervienen en evaluar una oportunidad, y se decide cuáles discriminan en la búsqueda
propia. Un fondo que solo quiere más de 50 MW en transporte y una cooperativa que busca
3 MW junto a un pueblo no deberían ver el mismo mapa.

Tres decisiones que gobiernan este módulo:

- **Se distingue lo que DECIDE de lo que INFORMA.** De todo lo que hemos cargado, lo que
  convierte un sí en un no es poco y muy concreto: la capacidad del nudo, la prohibición de
  emplazamiento, el umbral de acuerdos previos. Lo demás acompaña. Presentarlo todo junto
  haría creer que la categoría de red descarta un proyecto, y no lo hace: lo encarece.

- **La cobertura se mide contra la base, no se declara aquí.** Un criterio con el 3% de los
  datos cargados no sirve para filtrar por bien definido que esté, y quien configura tiene
  derecho a saberlo ANTES de apoyarse en él. Por eso cada criterio dice contra qué tabla se
  comprueba, en vez de traer un porcentaje escrito a mano que envejece mal.

- **Lo que no tenemos también está en el catálogo.** El criterio del centro de
  transformación es el más potente que existe en la ley y el dato no es público; queda
  aquí, documentado y desactivado, para que nadie vuelva a proponerlo dentro de seis meses
  sin saber que ya se investigó.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Criterio:
    """Una variable que interviene en evaluar una oportunidad."""

    clave: str
    nombre: str
    familia: str  # red | juridico | tecnico | territorial | financiero
    # Si decide un sí o un no, o si solo acompaña. Es la distinción que evita que el motor
    # descarte proyectos por cosas que solo los encarecen.
    discrimina: bool
    fuente: str
    unidad: str | None = None
    activo_por_defecto: bool = False
    # Contra qué se comprueba cuánto hay cargado de verdad. None cuando el dato no existe.
    tabla_de_cobertura: str | None = None
    disponible: bool = True
    norma: str | None = None
    nota: str = ""


CRITERIOS: tuple = (
    # --- Red: lo que decide si cabe el proyecto ---------------------------------------
    Criterio(
        clave="capacidad_nudo",
        nombre="Capacidad de acceso disponible en el nudo",
        familia="red",
        discrimina=True,
        fuente="Publicación mensual de REE y de las cinco distribuidoras",
        unidad="MW",
        activo_por_defecto=True,
        tabla_de_cobertura="red.capacidad_rdt",
        norma="Circular 1/2021 de la CNMC, art. 12",
        nota="El dato base de todo. Se actualiza cada mes y por eso el sistema puede avisar "
             "de capacidad que se libera.",
    ),
    Criterio(
        clave="tension_nudo",
        nombre="Tensión del punto de conexión",
        familia="red",
        discrimina=True,
        fuente="Maestro de nudos y subestaciones",
        unidad="kV",
        activo_por_defecto=True,
        tabla_de_cobertura="red.nudo_rdt",
        nota="Manda sobre la potencia para la categoría de red: a partir de 110 kV un "
             "proyecto es tipo D aunque sea pequeño.",
    ),
    Criterio(
        clave="distancia_al_nudo",
        nombre="Distancia del emplazamiento al punto de conexión",
        familia="red",
        discrimina=True,
        fuente="Geometría de subestaciones",
        unidad="m",
        activo_por_defecto=True,
        tabla_de_cobertura="red.subestacion",
        nota="Los nudos no tienen coordenadas propias: se localizan por la subestación que "
             "los materializa, y ese enlace no cubre toda la red.",
    ),
    Criterio(
        clave="zona_capacidad_compartida",
        nombre="Zona de capacidad compartida",
        familia="red",
        discrimina=False,
        fuente="Publicación de REE",
        activo_por_defecto=False,
        tabla_de_cobertura="red.zona_rdt",
        nota="Dos nudos de la misma zona compiten por la misma capacidad: sumarlos por "
             "separado da un total que no existe.",
    ),

    # --- Jurídico: lo que puede cerrar la puerta ---------------------------------------
    Criterio(
        clave="prohibicion_emplazamiento",
        nombre="Prohibición autonómica de emplazamiento",
        familia="juridico",
        discrimina=True,
        fuente="Normativa de las 17 comunidades, verificada contra boletín",
        activo_por_defecto=True,
        tabla_de_cobertura="tramitacion.condicion",
        norma="Normativa autonómica; ver la ficha de cada comunidad",
        nota="Depende de dónde caiga exactamente el proyecto, así que no descarta el nudo: "
             "señala que hay que comprobarlo sobre el terreno.",
    ),
    Criterio(
        clave="facultad_expropiar",
        nombre="Facultad de expropiar el suelo",
        familia="juridico",
        discrimina=True,
        fuente="Ley 24/2013 y su historia de versiones",
        activo_por_defecto=True,
        tabla_de_cobertura="suelo.facultad_expropiar",
        norma="Ley 24/2013, art. 54.1",
        nota="Un almacenamiento sin generación no la tiene: el suelo deja de ser una "
             "variable negociable y pasa a ser condición previa.",
    ),
    Criterio(
        clave="umbral_acuerdo_previo",
        nombre="Superficie que hay que tener acordada antes de expropiar",
        familia="juridico",
        discrimina=False,
        fuente="Ley 24/2013 y normativa autonómica",
        unidad="%",
        activo_por_defecto=False,
        tabla_de_cobertura="suelo.umbral_acuerdo_previo",
        norma="Ley 24/2013, art. 55.2 bis",
        nota="No impide el proyecto pero condiciona el calendario: 50% estatal, 85% en "
             "Cataluña, y en Castilla y León además el 50% de las fincas.",
    ),
    Criterio(
        clave="plazo_tramitacion",
        nombre="Plazo legal de tramitación",
        familia="juridico",
        discrimina=False,
        fuente="Normativa de las 17 comunidades",
        unidad="meses",
        activo_por_defecto=False,
        tabla_de_cobertura="tramitacion.hito",
        nota="El plazo legal no es el real: en Castilla y León se midió una mediana de 6,0 "
             "meses con un rango de 2,5 a 8,4.",
    ),
    Criterio(
        clave="carga_economica_autonomica",
        nombre="Cánones y garantías de la comunidad",
        familia="juridico",
        discrimina=False,
        fuente="Normativa de las 17 comunidades",
        activo_por_defecto=False,
        tabla_de_cobertura="tramitacion.condicion",
        nota="Rara vez descarta, pero mueve cientos de miles de euros y casi nunca está en "
             "el modelo financiero.",
    ),

    # --- Técnico: lo que cuesta dinero -------------------------------------------------
    Criterio(
        clave="categoria_red",
        nombre="Categoría de módulo (A, B, C o D)",
        familia="tecnico",
        discrimina=False,
        fuente="RD 647/2020 y Orden TED/749/2020",
        activo_por_defecto=False,
        tabla_de_cobertura="codigos_red.umbral",
        norma="RD 647/2020, art. 8.1",
        nota="No impide el proyecto: lo encarece. Pasar de 4,9 a 5,1 MW añade seis "
             "requisitos de golpe.",
    ),
    Criterio(
        clave="escalon_reactiva",
        nombre="Régimen completo de potencia reactiva",
        familia="tecnico",
        discrimina=False,
        fuente="Orden TED/749/2020, anexo I",
        unidad="MW",
        activo_por_defecto=False,
        tabla_de_cobertura="codigos_red.escalon",
        norma="Orden TED/749/2020, anexo I, ap. 2.3.2.2",
        nota="Escalón en 15 MW que NO cambia la categoría pero sí el presupuesto, y se mide "
             "en el punto de conexión: hay que compensar la línea de evacuación.",
    ),
    Criterio(
        clave="centro_de_control",
        nombre="Centro de control obligatorio",
        familia="tecnico",
        discrimina=False,
        fuente="RD 413/2014, art. 7.c)",
        unidad="MW",
        activo_por_defecto=False,
        tabla_de_cobertura="codigos_red.escalon",
        norma="RD 413/2014, art. 7.c)",
        nota="Desde 5 MW (0,5 en territorios no peninsulares). No hace falta propio: se "
             "delega, pero el coste es del generador.",
    ),

    # --- Territorial: dónde se puede poner ---------------------------------------------
    Criterio(
        clave="capas_territoriales",
        nombre="Capas de restricción territorial",
        familia="territorial",
        discrimina=True,
        fuente="116 servicios WMS/WFS oficiales catalogados",
        activo_por_defecto=True,
        tabla_de_cobertura="capas.geometria",
        nota="La cobertura es parcial: que ninguna capa toque un punto NO significa que no "
             "haya restricciones, significa que no se ha mirado ahí.",
    ),
    Criterio(
        clave="superficie_disponible",
        nombre="Superficie libre en el entorno",
        familia="territorial",
        discrimina=True,
        fuente="Catastro y capas de suelo",
        unidad="ha",
        # Desactivado y marcado como no disponible porque su tabla está VACÍA. Con él
        # activo, el motor de fábrica descartaba los 1.453 nudos con margen: cero
        # hectáreas cargadas se leen como cero hectáreas libres. Un criterio sin datos
        # no filtra, arrasa.
        activo_por_defecto=False,
        tabla_de_cobertura="catastro.edificio",
        # Sigue en falso: el ingestor funciona y hay un municipio cargado de los ~8.100.
        # Marcarlo disponible con esa cobertura sería peor que no tenerlo, porque el motor
        # descartaría toda España menos un pueblo de Alicante.
        disponible=False,
        nota="INGESTOR LISTO, COBERTURA MÍNIMA. Los edificios de Catastro se cargan por "
             "municipio desde el ATOM y de ahí sale la cubierta. Hasta que la carga cubra "
             "una parte seria del país, el criterio queda apagado y quien necesite filtrar "
             "por superficie puede aportar su propio valor en la configuración.",
    ),
    Criterio(
        clave="radio_autoconsumo",
        nombre="Radio de proximidad para autoconsumo",
        familia="territorial",
        discrimina=False,
        fuente="RD 244/2019, art. 3.g)",
        unidad="m",
        activo_por_defecto=False,
        tabla_de_cobertura="autoconsumo.criterio_proximidad",
        norma="RD 244/2019, art. 3.g).iii, redacción del RDL 7/2026",
        nota="5.000 m para fotovoltaica o eólica de hasta 5 MW desde el 22/03/2026. El área "
             "de búsqueda se multiplicó por 6,25 respecto de los 2.000 m anteriores.",
    ),
    Criterio(
        clave="reto_demografico",
        nombre="Municipio de reto demográfico",
        familia="territorial",
        discrimina=False,
        fuente="Listado del IDAE al que remite la Orden TED/764/2024",
        activo_por_defecto=False,
        tabla_de_cobertura=None,
        disponible=False,
        norma="Orden TED/764/2024, criterio C.1.3",
        nota="PENDIENTE DE CARGAR. La fuente existe y está verificada (XLSX del IDAE, y el "
             "nomenclátor del INE con todas las entidades singulares por un solo POST), "
             "pero aún no se ha ingerido.",
    ),

    # --- Lo que NO tenemos, documentado para no volver a proponerlo --------------------
    Criterio(
        clave="cups_centro_transformacion",
        nombre="Punto de suministro y su centro de transformación",
        familia="territorial",
        discrimina=True,
        fuente="Ninguna: el dato vive en el GIS interno de cada distribuidora",
        activo_por_defecto=False,
        tabla_de_cobertura=None,
        disponible=False,
        norma="RD 244/2019, art. 3.g).ii",
        nota="NO EXISTE fuente pública, y es callejón por diseño regulatorio: la obligación "
             "de publicar de las Circulares 1/2021 y 1/2024 de la CNMC se detiene en las "
             "barras de subestación de tensión superior a 1 kV, y un centro de "
             "transformación no es subestación. Verificado por tres vías independientes; "
             "OpenStreetMap cubre en torno al 2%. Es el criterio MÁS potente de la ley "
             "(sin límite de distancia ni de potencia) y por eso queda aquí documentado: "
             "quien prometa un mapa nacional basado en él sobre datos públicos se lo está "
             "inventando.",
    ),
    Criterio(
        clave="demanda_local",
        nombre="Consumo eléctrico y contratos del entorno",
        familia="territorial",
        discrimina=False,
        fuente="Datadis, API pública agregada por municipio y código postal",
        unidad="MWh",
        activo_por_defecto=False,
        tabla_de_cobertura=None,
        disponible=False,
        nota="PENDIENTE. Es lo que convierte «aquí hay capacidad» en «aquí hay capacidad Y "
             "hay quien consuma». El endpoint existe y responde 401 sin token; el registro "
             "de la plataforma está dando problemas.",
    ),
)

_POR_CLAVE = {c.clave: c for c in CRITERIOS}

AVISO_SIN_CRITERIOS = (
    "Esta configuración no activa ningún criterio: el motor no filtrará nada y devolverá "
    "la red entera. Es legítimo para explorar, pero no es una búsqueda."
)


def criterios() -> list:
    return list(CRITERIOS)


def criterio(clave: str) -> Criterio:
    if clave not in _POR_CLAVE:
        raise KeyError(
            f"criterio desconocido: '{clave}'. Ignorarlo en silencio daría una búsqueda "
            f"que parece filtrada y no lo está."
        )
    return _POR_CLAVE[clave]


def familias() -> list:
    """Las familias en orden de aparición, sin repetir."""
    vistas, orden = set(), []
    for c in CRITERIOS:
        if c.familia not in vistas:
            vistas.add(c.familia)
            orden.append(c.familia)
    return orden


def criterios_de_familia(familia: str) -> list:
    return [c for c in CRITERIOS if c.familia == familia]


def criterios_no_disponibles() -> list:
    """Lo que el motor sabría mirar pero aún no puede. Es la hoja de ruta de datos."""
    return [c for c in CRITERIOS if not c.disponible]


@dataclass(frozen=True)
class Configuracion:
    """Qué criterios discriminan en la búsqueda de este usuario.

    Se guarda y se recupera para que cada desarrollador reciba mes a mes las oportunidades
    filtradas según SU criterio, no según el nuestro.

    Y admite VALORES APORTADOS: cuando el sistema no tiene un dato, quien sí lo sabe puede
    ponerlo en vez de quedarse sin ese filtro. Un promotor conoce la superficie de su
    parcela aunque Catastro no esté cargado todavía. Así el motor nunca se queda sin
    funcionar por un hueco de datos, que era justo lo que había que evitar.
    """

    activos: frozenset = field(default_factory=frozenset)
    # clave del criterio → valor que pone el usuario. Es una hipótesis SUYA, no un dato
    # del sistema, y el aviso lo dice para que no se confundan al leer el resultado.
    aportados: dict = field(default_factory=dict)

    @classmethod
    def por_defecto(cls) -> "Configuracion":
        """Los que deciden y están disponibles. Lo demás informa, no filtra."""
        return cls(
            activos=frozenset(
                c.clave for c in CRITERIOS if c.activo_por_defecto and c.disponible
            )
        )

    @classmethod
    def desde_dict(cls, datos: dict) -> "Configuracion":
        return cls(
            activos=frozenset(datos.get("activos", ())),
            aportados=dict(datos.get("aportados", {})),
        )

    def como_dict(self) -> dict:
        return {"activos": sorted(self.activos), "aportados": dict(self.aportados)}

    def con(self, clave: str) -> "Configuracion":
        criterio(clave)  # revienta si no existe: mejor que activar humo
        return Configuracion(activos=self.activos | {clave}, aportados=self.aportados)

    def sin(self, clave: str) -> "Configuracion":
        return Configuracion(activos=self.activos - {clave}, aportados=self.aportados)

    def aportando(self, clave: str, valor) -> "Configuracion":
        """El usuario pone un dato que el sistema no tiene, y el criterio pasa a contar.

        Activarlo a la vez no es un atajo: aportar un valor y que siguiera sin discriminar
        sería exactamente lo contrario de lo que quiere quien lo aporta.
        """
        criterio(clave)
        return Configuracion(
            activos=self.activos | {clave},
            aportados={**self.aportados, clave: valor},
        )

    def valor_aportado(self, clave: str):
        """Lo que puso el usuario para ese criterio, o None si no puso nada."""
        return self.aportados.get(clave)

    @property
    def aviso(self) -> str:
        """Lo que hay que decirle a quien usa esta configuración."""
        if not self.activos:
            return AVISO_SIN_CRITERIOS

        # Lo aportado por el usuario ya no es un hueco, pero tampoco es un dato del
        # sistema: es una hipótesis suya, y quien lea el resultado tiene que distinguirlo.
        suplidos = sorted(c for c in self.activos if c in self.aportados)
        huecos = sorted(
            c for c in self.activos
            if not criterio(c).disponible and c not in self.aportados
        )

        partes = []
        if huecos:
            partes.append(
                f"Criterios activos sin dato cargado ({', '.join(huecos)}): no filtrarán "
                f"nada, y su ausencia no debe leerse como que no hay restricción."
            )
        if suplidos:
            partes.append(
                f"Criterios con valor aportado por el usuario ({', '.join(suplidos)}): el "
                f"resultado depende de esa hipótesis, no de un dato del sistema."
            )
        return " ".join(partes)


def cobertura_real(conn) -> list:
    """Cuántas filas hay de verdad detrás de cada criterio.

    Se mide contra la base en vez de escribirlo aquí porque un porcentaje a mano envejece
    mal y nadie lo actualiza. Es la respuesta a la única pregunta que importa antes de
    apoyarse en un filtro: ¿puedo fiarme de este dato?
    """
    salida = []
    with conn.cursor() as cur:
        for c in CRITERIOS:
            if not c.tabla_de_cobertura:
                salida.append({
                    "clave": c.clave, "nombre": c.nombre, "familia": c.familia,
                    "discrimina": c.discrimina, "filas": None,
                    "estado": "sin datos", "nota": c.nota,
                })
                continue
            try:
                cur.execute(f"SELECT count(*) FROM {c.tabla_de_cobertura}")
                filas = cur.fetchone()[0]
            except Exception:
                # Una tabla que no existe todavía no es un fallo del catálogo: es un
                # criterio pendiente de cargar, y así se reporta.
                conn.rollback()
                filas = 0
            salida.append({
                "clave": c.clave, "nombre": c.nombre, "familia": c.familia,
                "discrimina": c.discrimina, "filas": filas,
                "estado": "cargado" if filas else "vacío",
                "nota": c.nota,
            })
    return salida
