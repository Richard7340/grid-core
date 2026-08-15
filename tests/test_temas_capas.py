"""Qué capa de cada servicio responde a cada pregunta de la prefactibilidad.

Cada comunidad nombra sus capas a su manera: la misma pregunta es
`en_cyl_rednatura2000_zec_vw` en Castilla y León, `zepa` en Murcia,
`WMS_EENN` en Canarias y `ESPAISNATURALS_XARNAT_2000` en Cataluña.

Todos los casos de este fichero salen del catálogo real, incluidos los que NO deben
casar. Buscar "natura" a secas trae playas naturales e imágenes de satélite en color
natural; buscar "cañada" trae un sendero de Navarra. Un falso positivo aquí ensucia el
informe, pero un falso negativo dice "sin afección" donde la hay.
"""

from grid_core.capas.temas import clasificar


def test_reconoce_red_natura_como_la_llama_cada_comunidad():
    assert "red_natura_2000" in clasificar("en_cyl_rednatura2000_zec_vw", "Red Natura 2000 CyL ZEC")
    assert "red_natura_2000" in clasificar("zepa", "zepa")
    assert "red_natura_2000" in clasificar("ESPAISNATURALS_XARNAT_2000", "")
    assert "red_natura_2000" in clasificar("LIC_ES24", "Lugares de Importancia Comunitaria")
    assert "red_natura_2000" in clasificar("ZEC", "ZEC")


def test_no_confunde_una_imagen_de_satelite_con_un_espacio_protegido():
    """Caso real de Navarra: una ortoimagen en 'Color Natural'."""
    temas = clasificar("SENTINEL_Ras_CN_20260404_SR", "SENTINEL-2 04/04/2026 Color Natural")

    assert "red_natura_2000" not in temas
    assert "espacios_naturales_protegidos" not in temas


def test_no_confunde_una_playa_natural_con_un_espacio_protegido():
    """Caso real del País Vasco."""
    temas = clasificar("O_2_Hondartza_Naturalak_Playas_Naturales", "")

    assert "espacios_naturales_protegidos" not in temas


def test_reconoce_espacios_naturales_protegidos():
    assert "espacios_naturales_protegidos" in clasificar("IDEM_MA_ENP", "Espacios Naturales Protegidos (ENP)")
    assert "espacios_naturales_protegidos" in clasificar("WMS_EENN", "IDECanarias Espacios Naturales Protegidos")
    assert "espacios_naturales_protegidos" in clasificar("CICTEX_LUGARES_PROTEGIDOS", "Espacios Naturales Protegidos")


def test_reconoce_zonas_inundables_incluido_su_periodo_de_retorno():
    assert "zonas_inundables" in clasificar("NZ.Flood.FluvialT10", "Fluvial T = 10 años")
    assert "zonas_inundables" in clasificar("AIGUA_CONQUES_ARPSI", "")
    assert "zonas_inundables" in clasificar("inundabilidad_inundabilidad_CAPV_500", "")
    assert "zonas_inundables" in clasificar("Peligrosidad por Inundaciones", "Peligrosidad por Inundaciones")


def test_reconoce_vias_pecuarias():
    assert "vias_pecuarias" in clasificar("znie_cyl_vvpp_ejes", "Vías Pecuarias CyL: ejes")
    assert "vias_pecuarias" in clasificar("IDEM_MA_VIAS_PECUARIAS", "Red de Vías Pecuarias de la Comunidad")
    assert "vias_pecuarias" in clasificar("RAMADERIA_CAMINSRAMADERS", "")
    assert "vias_pecuarias" in clasificar("vias_pecuarias:rgvp_2020", "rgvp_2020")


def test_no_confunde_un_sendero_con_una_via_pecuaria():
    """Caso real de Navarra: un sendero de pequeño recorrido que pasa por una cañada."""
    temas = clasificar("DOTACI_Lin_PRNA205", "PR-NA 205. Arga - Nekeas - Cañada de Andia")

    assert "vias_pecuarias" not in temas


def test_reconoce_montes_de_utilidad_publica():
    assert "montes_utilidad_publica" in clasificar("IDEM_MA_MONTES_UP", "Montes de Utilidad Pública")
    assert "montes_utilidad_publica" in clasificar("propiedad_montes:propiedad_montes_2025", "")
    assert "montes_utilidad_publica" in clasificar("MONTES", "Montes de Utilidad Pública")


def test_reconoce_patrimonio_y_arqueologia():
    assert "patrimonio_cultural" in clasificar("pacu_cyl_bic_inmu_vw", "BIC inmuebles")
    assert "patrimonio_cultural" in clasificar("arqueologia_yacimientos", "")
    assert "patrimonio_cultural" in clasificar("PATRIMONI_BCIL_ARQUEOLOGIC", "")
    assert "patrimonio_cultural" in clasificar("ZSA_EXPEDIENTE", "Zona de Servidumbre Arqueológica")


def test_reconoce_planeamiento_urbanistico():
    assert "planeamiento_urbanistico" in clasificar("VPLA_V_CLASIFICACION", "Clasificación del suelo")
    assert "planeamiento_urbanistico" in clasificar("CICTEX_URBANISMO", "Urbanismo")
    assert "planeamiento_urbanistico" in clasificar("planeamiento", "Planeamiento municipal")
    # El SIU nacional, que es el respaldo de las comunidades sin servicio propio.
    assert "planeamiento_urbanistico" in clasificar("OGC_Clases_Suelo", "OGC_Clases_Suelo")
    assert "planeamiento_urbanistico" in clasificar("CLASSIFICACIO", "Classificació del sòl")


def test_una_capa_puede_servir_para_varias_preguntas():
    """Red Natura ES un espacio protegido: ambas etiquetas son ciertas a la vez."""
    temas = clasificar("rn2000", "Red Natura 2000: espacio natural protegido")

    assert "red_natura_2000" in temas
    assert "espacios_naturales_protegidos" in temas


def test_una_capa_que_no_nos_interesa_no_recibe_ningun_tema():
    assert clasificar("temperatura_media_anual", "Temperatura media anual") == set()
    assert clasificar("IDEM_POBLACION_2024", "Densidad de población") == set()
    assert clasificar("ortofoto_pnoa_maxima_actualidad", "Ortofoto PNOA") == set()


def test_reconoce_carreteras_y_su_servidumbre():
    assert "carreteras" in clasificar("TN.RoadTransportNetwork.RoadLink", "Red viaria")
    assert "carreteras" in clasificar("IDEM_BTA_10M_REDVIARIA_POL_11", "Red viaria de Madrid")
    assert "carreteras" in clasificar("carreteras_autonomicas", "Carreteras")


def test_no_confunde_un_camino_rural_con_una_carretera_del_estado():
    assert "carreteras" not in clasificar("caminos_rurales", "Caminos rurales y pistas")


def test_reconoce_el_dominio_publico_hidraulico_de_andalucia():
    """REDIAM republica el DPH mientras el servicio del ministerio está caído."""
    assert "dominio_publico_hidraulico" in clasificar("cauces_dph_deslindado_inter", "")
    assert "dominio_publico_hidraulico" in clasificar("AIGUA_DPH", "")
    assert "dominio_publico_hidraulico" in clasificar("Zona_flujo_preferente_intra", "")


def test_no_confunde_el_modelo_del_terreno_con_la_zona_inundable():
    """Caso real del SNCZI: 'Modelo Digital del Terreno de las ARPSIs' es la elevación
    con la que se CALCULAN las zonas inundables, no las zonas inundables. Consultarlo no
    dice si un punto se inunda."""
    temas = clasificar("EL.GridCoverage", "Modelo Digital del Terreno de las ARPSIs")

    assert "zonas_inundables" not in temas


def test_reconoce_el_dominio_publico_hidraulico_en_las_lenguas_oficiales():
    """Augas de Galicia publica 'Zona_Fluxo_Preferente'; buscar solo 'flujo' deja a
    Galicia sin cobertura de un dato bloqueante."""
    assert "dominio_publico_hidraulico" in clasificar("Zona_Fluxo_Preferente", "")
    assert "dominio_publico_hidraulico" in clasificar("2", "Estimación de cauce público cartográfico")
    assert "dominio_publico_hidraulico" in clasificar("DPH+ZS+ZP", "Dominio público, servidumbre y policía")
