"""Sacar un proyecto de un anuncio de boletín, sin inventarse lo que no dice.

Cada comunidad publica sus proyectos cuando alcanzan una fase, en prosa administrativa.
Reunidos dan lo que hoy no existe: cuánto se tarda DE VERDAD, quién está desarrollando
dónde, y qué capacidad se está pidiendo en cada nudo.

Todos los anuncios de este fichero son REALES, copiados del BOCYL. La prosa es traicionera
en tres sitios, y por eso hay un test para cada uno:

- Las comillas angulares sirven para todo: el nombre de la planta, el promotor y hasta la
  subestación de conexión. Distinguirlos exige mirar lo que va delante.
- "Hibridación" no es una tecnología: es una fotovoltaica que añade baterías a una planta
  existente, y confundirla con un proyecto nuevo duplicaría la capacidad contada.
- Una prórroga de una declaración ambiental NO es una fase nueva del proyecto. Contarla
  como tal falsearía la medición de plazos, que es justo para lo que sirve todo esto.
"""

from grid_core.ingesta.boletin import extraer_proyecto


# ---------------------------------------------------------------------------
# Anuncios reales del BOCYL
# ---------------------------------------------------------------------------

INFORMACION_PUBLICA = (
    "ANUNCIO del Servicio Territorial de Industria, Comercio y Economía de Salamanca, "
    "por el que se somete a información pública la solicitud de autorización "
    "administrativa previa de una instalación de producción de energía eléctrica, por "
    "tecnología fotovoltaica, denominada «FV Vitigudino», en el término municipal de "
    "Vitigudino (Salamanca)."
)

RESOLUCION_CONSTRUCCION = (
    "RESOLUCIÓN de 27 de enero de 2026, del Servicio Territorial de Industria, Comercio y "
    "Economía de Zamora, por la que se otorga la autorización administrativa de "
    "construcción y se declara de utilidad pública el proyecto de la planta solar "
    "fotovoltaica «Lan Zamora», en el término municipal de Zamora. N.º planta: 9133."
)

PRORROGA_AMBIENTAL = (
    "ORDEN MAV/397/2026, de 29 de abril, por la que se acuerda la prórroga de la vigencia "
    "de la declaración de impacto ambiental del proyecto de planta solar fotovoltaica "
    "«Boedo 2» de 47,66 MWp y línea de evacuación de 30 kV hasta «SET Boedo», en el "
    "término municipal de Alar del Rey (Palencia), promovido por «Vals Energy Power, S.L.»"
)

HIBRIDACION = (
    "RESOLUCIÓN de 19 de diciembre de 2025, del Servicio Territorial de Industria, "
    "Comercio y Economía de Burgos, por la que se otorga autorización administrativa "
    "previa, autorización administrativa de construcción y declaración, en concreto, de "
    "utilidad pública para hibridación de una instalación de producción de energía "
    "eléctrica, denominada «Hibridación Villalta»."
)


# ---------------------------------------------------------------------------
# Lo básico
# ---------------------------------------------------------------------------

def test_saca_la_denominacion_del_proyecto():
    assert extraer_proyecto(INFORMACION_PUBLICA).denominacion == "FV Vitigudino"


def test_reconoce_la_fase_de_informacion_publica():
    assert extraer_proyecto(INFORMACION_PUBLICA).fase == "informacion_publica"


def test_reconoce_la_autorizacion_de_construccion():
    assert extraer_proyecto(RESOLUCION_CONSTRUCCION).fase == "autorizacion_construccion"


def test_saca_el_municipio_y_la_provincia():
    p = extraer_proyecto(INFORMACION_PUBLICA)

    assert p.municipio == "Vitigudino"
    assert p.provincia == "Salamanca"


def test_saca_la_provincia_aunque_el_municipio_no_la_lleve_entre_parentesis():
    """'en el término municipal de Zamora' sin paréntesis: la provincia va en el órgano."""
    p = extraer_proyecto(RESOLUCION_CONSTRUCCION)

    assert p.municipio == "Zamora"


def test_saca_la_potencia_con_la_coma_decimal_espanola():
    assert extraer_proyecto(PRORROGA_AMBIENTAL).potencia_mw == 47.66


def test_reconoce_la_tecnologia_fotovoltaica():
    assert extraer_proyecto(INFORMACION_PUBLICA).tecnologia == "FV"


# ---------------------------------------------------------------------------
# Las tres trampas de la prosa administrativa
# ---------------------------------------------------------------------------

def test_no_confunde_al_promotor_con_el_nombre_de_la_planta():
    """Las comillas angulares sirven para los dos: hay que mirar lo que va delante."""
    p = extraer_proyecto(PRORROGA_AMBIENTAL)

    assert p.denominacion == "Boedo 2"
    assert p.promotor == "Vals Energy Power, S.L."


def test_no_confunde_la_subestacion_con_el_nombre_de_la_planta():
    """'hasta «SET Boedo»' es el nudo de conexión, no el proyecto."""
    p = extraer_proyecto(PRORROGA_AMBIENTAL)

    assert p.denominacion == "Boedo 2"
    assert p.nudo_declarado == "SET Boedo"


def test_una_prorroga_ambiental_no_es_una_fase_del_proyecto():
    """Contarla como fase falsearía la medición de plazos, que es para lo que sirve esto."""
    p = extraer_proyecto(PRORROGA_AMBIENTAL)

    assert p.fase == "prorroga_ambiental"
    assert p.cuenta_para_plazos is False


def test_una_hibridacion_se_marca_como_tal_y_no_como_planta_nueva():
    """Contarla como proyecto nuevo duplicaría la capacidad del nudo."""
    p = extraer_proyecto(HIBRIDACION)

    assert p.es_hibridacion is True
    assert p.tecnologia == "BESS_HIB"


def test_una_fase_reconocida_si_cuenta_para_plazos():
    assert extraer_proyecto(INFORMACION_PUBLICA).cuenta_para_plazos is True


# ---------------------------------------------------------------------------
# Lo que no se sabe se deja vacío
# ---------------------------------------------------------------------------

def test_lo_que_el_anuncio_no_dice_se_queda_en_blanco():
    """El anuncio de Vitigudino no da potencia ni promotor: no se rellenan a ojo."""
    p = extraer_proyecto(INFORMACION_PUBLICA)

    assert p.potencia_mw is None
    assert p.promotor is None


def test_la_tension_de_la_linea_no_se_confunde_con_la_potencia_de_la_planta():
    """'línea de evacuación de 30 kV' son kilovoltios, no megavatios."""
    p = extraer_proyecto(PRORROGA_AMBIENTAL)

    assert p.potencia_mw == 47.66
    assert p.tension_kv == 30.0


def test_un_texto_que_no_es_un_anuncio_de_proyecto_no_devuelve_nada():
    ruido = "ORDEN por la que se convocan subvenciones para la mejora de caminos rurales."

    assert extraer_proyecto(ruido) is None


# ---------------------------------------------------------------------------
# Casos que fallaron al pasar el extractor por el corpus real
# ---------------------------------------------------------------------------

def test_una_sociedad_no_es_el_nombre_de_una_planta():
    """Caso real: «Planta FV102, S.L.» se colaba como denominación del proyecto.

    Una forma societaria al final delata a un promotor aunque no lleve delante el
    'promovido por' que normalmente lo identifica.
    """
    texto = (
        "ANUNCIO por el que se somete a información pública la solicitud de autorización "
        "administrativa previa de la planta solar fotovoltaica «Valdelosa Solar», en el "
        "término municipal de Valdelosa (Salamanca), de «Planta FV102, S.L.»"
    )
    p = extraer_proyecto(texto)

    assert p.denominacion == "Valdelosa Solar"
    assert p.promotor == "Planta FV102, S.L."


def test_reconoce_las_formas_societarias_habituales():
    for forma in ("S.L.", "S.A.", "S.L.U.", "S.A.U.", "SLU"):
        texto = (
            f"ANUNCIO por el que se somete a información pública la planta fotovoltaica "
            f"«Solar Uno», en el término municipal de Ávila (Ávila), de «Energías {forma}»"
        )
        assert extraer_proyecto(texto).denominacion == "Solar Uno"


def test_una_electrolizadora_es_hidrogeno_y_no_fotovoltaica():
    """Caso real de Zamora: el anuncio nombra la FV que la alimenta y despistaba."""
    texto = (
        "ANUNCIO relativo a la declaración de impacto ambiental del proyecto de planta "
        "electrolizadora para producción de hidrógeno verde «H2 Moreruela» asociada a "
        "planta fotovoltaica de 49,95 MW, en el término municipal de Granja de "
        "Moreruela (Zamora)."
    )

    assert extraer_proyecto(texto).tecnologia == "H2"


def test_una_denegacion_se_registra_como_tal():
    """Saber qué se DENIEGA vale tanto como saber qué se aprueba, y es más difícil de ver."""
    texto = (
        "ORDEN MAV/20/2026, de 13 de enero, relativa a la denegación de la autorización "
        "ambiental para la planta solar fotovoltaica «Sol de Castilla», en el término "
        "municipal de Palencia (Palencia)."
    )
    p = extraer_proyecto(texto)

    assert p.fase == "denegacion"
    assert p.cuenta_para_plazos is False


# ---------------------------------------------------------------------------
# Cifras imposibles: el boletín también se equivoca
# ---------------------------------------------------------------------------
#
# Caso real del BOCYL (17/07/2026): «una instalación de almacenamiento de 20.367 MW».
# En español el punto separa miles, así que son veinte mil megavatios de baterías. La
# competencia autonómica llega a 50 MW: es un error de puntuación del propio anuncio.
#
# No se puede saber si quisieron decir 20,367 MW o 20.367. Elegir una lectura sería
# inventar; guardar la literal metería 20 GW fantasma en la capacidad de un nudo. Se
# marca como dudosa y se deja fuera de los agregados.

ALMACENAMIENTO_IMPOSIBLE = (
    "RESOLUCIÓN de 7 de julio de 2026, del Servicio Territorial de Industria, Comercio y "
    "Economía de Soria, de autorización administrativa previa y autorización "
    "administrativa de construcción de la hibridación del parque eólico «BESS Rea "
    "Unificado» con una instalación de almacenamiento de 20.367 MW, en el término "
    "municipal de Trévago (Soria), promovido por «Danta de Energías, S.A.»."
)


def test_una_potencia_imposible_se_marca_como_dudosa():
    p = extraer_proyecto(ALMACENAMIENTO_IMPOSIBLE)

    assert p.potencia_dudosa is True


def test_una_potencia_dudosa_no_entra_en_los_agregados():
    """Veinte gigavatios fantasma falsearían la saturación de un nudo entero."""
    p = extraer_proyecto(ALMACENAMIENTO_IMPOSIBLE)

    assert p.potencia_para_agregar is None


def test_una_potencia_dudosa_conserva_lo_que_decia_el_anuncio():
    """Se guarda para que alguien pueda ir al boletín y comprobarlo, no se borra."""
    p = extraer_proyecto(ALMACENAMIENTO_IMPOSIBLE)

    assert p.potencia_mw == 20367.0
    assert "20.367" in p.aviso_de_potencia


def test_una_potencia_normal_no_se_marca_ni_se_excluye():
    p = extraer_proyecto(PRORROGA_AMBIENTAL)

    assert p.potencia_dudosa is False
    assert p.potencia_para_agregar == 47.66


def test_el_limite_de_lo_plausible_deja_pasar_un_proyecto_grande_de_verdad():
    """Los de competencia estatal son legítimos y llegan a varios cientos de MW."""
    texto = (
        "ANUNCIO por el que se somete a información pública el parque eólico «Meseta "
        "Norte» de 300 MW, en el término municipal de Burgos (Burgos)."
    )
    p = extraer_proyecto(texto)

    assert p.potencia_dudosa is False
    assert p.potencia_para_agregar == 300.0
