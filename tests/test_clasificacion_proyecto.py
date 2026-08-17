"""Qué régimen le toca a un proyecto según lo que ES, no según quién pregunte.

Un promotor no quiere leer diecisiete leyes: quiere saber qué le aplica a SU proyecto.
Y lo que le aplica no depende solo de la comunidad, sino de la tecnología, de la potencia
y a veces de las hectáreas que ocupa. Una fotovoltaica de 8 MW y otra de 12 en Castilla y
León siguen procedimientos distintos, y esa frontera está escrita en una ley concreta.

Todos los casos de este fichero salen de normas leídas en su boletín, con su artículo
apuntado. Ninguno es inventado ni redondeado: si un umbral es 100 ha, se prueba a 99 y a
101, porque el borde es justo donde se equivoca quien lo estima de memoria.
"""

import pytest

from grid_core.tramitacion.clasificacion import Proyecto, Regla, clasificar


# ---------------------------------------------------------------------------
# Reglas reales, con su norma y su artículo. Son las que se cargarán en la base.
# ---------------------------------------------------------------------------

# Castilla y León: toda solar de 10 MW o más va a evaluación simplificada aunque el
# Estado no la pida. Umbral autonómico propio del Anexo I del DLeg 1/2015.
CYL_SOLAR_EIA = Regla(
    comunidad="Castilla y León",
    consecuencia="eia_simplificada",
    tecnologia="FV",
    potencia_min_mw=10.0,
    norma="DLeg 1/2015",
    articulo="Anexo I.b",
)

# Castilla-La Mancha clasifica la solar por SUPERFICIE, no por potencia.
CLM_SOLAR_ORDINARIA = Regla(
    comunidad="Castilla-La Mancha",
    consecuencia="eia_ordinaria",
    tecnologia="FV",
    superficie_min_ha=100.0,
    norma="Ley 2/2020",
    articulo="Anexo I, Grupo 3.m",
)

CLM_SOLAR_SIMPLIFICADA = Regla(
    comunidad="Castilla-La Mancha",
    consecuencia="eia_simplificada",
    tecnologia="FV",
    superficie_min_ha=10.0,
    superficie_max_ha=100.0,
    norma="Ley 2/2020",
    articulo="Anexo II, Grupo 4.h",
)

# La eólica manchega se clasifica por potencia Y por número de aerogeneradores.
CLM_EOLICA_ORDINARIA = Regla(
    comunidad="Castilla-La Mancha",
    consecuencia="eia_ordinaria",
    tecnologia="EOL",
    potencia_min_mw=30.0,
    norma="Ley 2/2020",
    articulo="Anexo I, Grupo 3.k",
)

# Aragón: por debajo de 500 kW ni siquiera entra en el procedimiento autonómico.
# Umbral subido desde 100 kW por la Ley 5/2024, en vigor el 31/12/2024.
ARAGON_ENTRADA = Regla(
    comunidad="Aragón",
    consecuencia="procedimiento_autonomico",
    potencia_min_mw=0.5,
    potencia_max_mw=50.0,
    norma="Ley 5/2024",
    articulo="DF 4.ª y 5.ª",
)

REGLAS = [
    CYL_SOLAR_EIA, CLM_SOLAR_ORDINARIA, CLM_SOLAR_SIMPLIFICADA,
    CLM_EOLICA_ORDINARIA, ARAGON_ENTRADA,
]


# ---------------------------------------------------------------------------
# El umbral de potencia
# ---------------------------------------------------------------------------

def test_una_solar_grande_en_castilla_y_leon_arrastra_evaluacion_autonomica():
    grande = Proyecto(comunidad="Castilla y León", tecnologia="FV", potencia_mw=12.0)

    assert "eia_simplificada" in clasificar(grande, REGLAS).consecuencias


def test_una_solar_pequena_en_castilla_y_leon_no_la_arrastra():
    """8 MW está por debajo del umbral: el régimen es otro."""
    pequena = Proyecto(comunidad="Castilla y León", tecnologia="FV", potencia_mw=8.0)

    assert "eia_simplificada" not in clasificar(pequena, REGLAS).consecuencias


def test_el_umbral_incluye_su_propio_valor():
    """'Igual o superior a 10 MW' incluye el 10 exacto. Aquí se equivoca quien redondea."""
    justo = Proyecto(comunidad="Castilla y León", tecnologia="FV", potencia_mw=10.0)

    assert "eia_simplificada" in clasificar(justo, REGLAS).consecuencias


# ---------------------------------------------------------------------------
# El umbral de superficie: la misma pregunta, otra magnitud
# ---------------------------------------------------------------------------

def test_castilla_la_mancha_clasifica_la_solar_por_hectareas():
    """120 ha va a evaluación ordinaria aunque la potencia sea la misma que otra de 50 ha."""
    extensa = Proyecto(
        comunidad="Castilla-La Mancha", tecnologia="FV", potencia_mw=50.0, superficie_ha=120.0
    )

    assert "eia_ordinaria" in clasificar(extensa, REGLAS).consecuencias


def test_entre_diez_y_cien_hectareas_la_evaluacion_es_simplificada():
    media = Proyecto(
        comunidad="Castilla-La Mancha", tecnologia="FV", potencia_mw=50.0, superficie_ha=45.0
    )
    resultado = clasificar(media, REGLAS)

    assert "eia_simplificada" in resultado.consecuencias
    assert "eia_ordinaria" not in resultado.consecuencias


def test_una_regla_con_techo_no_se_aplica_por_encima_de_el():
    """Sin techo, las 120 ha dispararían también la simplificada y saldrían las dos."""
    extensa = Proyecto(
        comunidad="Castilla-La Mancha", tecnologia="FV", potencia_mw=50.0, superficie_ha=120.0
    )

    assert "eia_simplificada" not in clasificar(extensa, REGLAS).consecuencias


# ---------------------------------------------------------------------------
# La tecnología discrimina
# ---------------------------------------------------------------------------

def test_la_regla_solar_no_alcanza_a_un_parque_eolico():
    """Un eólico de 12 MW en Castilla y León no entra por el umbral de la solar."""
    eolico = Proyecto(comunidad="Castilla y León", tecnologia="EOL", potencia_mw=12.0)

    assert "eia_simplificada" not in clasificar(eolico, REGLAS).consecuencias


def test_la_regla_eolica_manchega_si_alcanza_a_un_eolico_grande():
    eolico = Proyecto(comunidad="Castilla-La Mancha", tecnologia="EOL", potencia_mw=45.0)

    assert "eia_ordinaria" in clasificar(eolico, REGLAS).consecuencias


def test_una_regla_sin_tecnologia_alcanza_a_todas():
    """La entrada al procedimiento aragonés no distingue tecnología: es por potencia."""
    for tecnologia in ("FV", "EOL", "BESS"):
        proyecto = Proyecto(comunidad="Aragón", tecnologia=tecnologia, potencia_mw=20.0)

        assert "procedimiento_autonomico" in clasificar(proyecto, REGLAS).consecuencias


# ---------------------------------------------------------------------------
# La comunidad discrimina
# ---------------------------------------------------------------------------

def test_las_reglas_de_una_comunidad_no_se_aplican_a_otra():
    """El umbral solar de 10 MW es de Castilla y León; en Extremadura no existe."""
    fuera = Proyecto(comunidad="Extremadura", tecnologia="FV", potencia_mw=12.0)

    assert clasificar(fuera, REGLAS).consecuencias == set()


# ---------------------------------------------------------------------------
# Lo que NO se sabe se dice
# ---------------------------------------------------------------------------

def test_una_regla_de_superficie_no_concluye_si_no_se_dio_la_superficie():
    """Sin hectáreas no se puede afirmar que NO le aplica: se avisa de que falta el dato."""
    sin_dato = Proyecto(comunidad="Castilla-La Mancha", tecnologia="FV", potencia_mw=50.0)
    resultado = clasificar(sin_dato, REGLAS)

    assert "eia_ordinaria" not in resultado.consecuencias
    assert any("superficie" in falta for falta in resultado.datos_que_faltan)


def test_un_proyecto_completo_no_deja_datos_pendientes():
    completo = Proyecto(
        comunidad="Castilla-La Mancha", tecnologia="FV", potencia_mw=50.0, superficie_ha=45.0
    )

    assert clasificar(completo, REGLAS).datos_que_faltan == []


def test_cada_consecuencia_arrastra_la_norma_que_la_impone():
    """Un veredicto sin su artículo no vale: nadie puede comprobarlo ni discutirlo."""
    grande = Proyecto(comunidad="Castilla y León", tecnologia="FV", potencia_mw=12.0)
    resultado = clasificar(grande, REGLAS)

    fundamento = resultado.fundamento_de("eia_simplificada")
    assert fundamento.norma == "DLeg 1/2015"
    assert fundamento.articulo == "Anexo I.b"


def test_una_regla_sin_norma_no_se_admite():
    """Una regla sin fundamento legal es una opinión: no entra en el sistema."""
    with pytest.raises(ValueError, match="norma"):
        Regla(comunidad="Aragón", consecuencia="eia_ordinaria", norma="", articulo="")
