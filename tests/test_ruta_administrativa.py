"""El camino completo de un proyecto: qué hitos, en qué orden, qué se entrega y cuándo.

Esto es lo que hoy no existe en ningún sitio gratis y por lo que un promotor pequeño paga
una consultora: la secuencia entera desde que solicita hasta que puede construir, con lo
que tiene que llevar a cada ventanilla.

La regla que gobierna todo el módulo: **el plazo legal y el plazo real son dos cosas
distintas y nunca se mezclan.** El primero es lo que la ley obliga a la administración;
el segundo es lo que tardó de verdad, medido sobre proyectos publicados en boletines. Un
promotor que planifica con el legal se lleva un disgusto; uno que solo ve el real no sabe
qué puede exigir. Se enseñan los dos, separados y con su origen.
"""

import pytest

from grid_core.tramitacion.ruta import Entregable, Hito, ruta_de


# Hitos reales de Castilla y León, del Decreto 46/2022 leído en el BOCYL.
PREVIA = Hito(
    comunidad="Castilla y León",
    nombre="autorizacion_previa",
    orden=1,
    plazo_legal_meses=6,
    silencio="desestimatorio",
    norma="Decreto 46/2022",
    articulo="art. 11.1",
    entregables=(
        Entregable("proyecto_basico", "Proyecto básico de la instalación"),
        Entregable("fondos_propios", "Acreditación del 20% de fondos propios", norma="art. 5.3"),
    ),
)

CONSTRUCCION = Hito(
    comunidad="Castilla y León",
    nombre="autorizacion_construccion",
    orden=2,
    plazo_legal_meses=3,
    silencio="desestimatorio",
    norma="Decreto 46/2022",
    articulo="art. 14.1",
    entregables=(Entregable("proyecto_ejecucion", "Proyecto de ejecución"),),
)

EXPLOTACION = Hito(
    comunidad="Castilla y León",
    nombre="autorizacion_explotacion",
    orden=3,
    plazo_legal_meses=1,
    silencio="desestimatorio",
    norma="Decreto 46/2022",
    articulo="art. 16.1",
)

HITOS = [CONSTRUCCION, PREVIA, EXPLOTACION]  # desordenados a propósito


def test_los_hitos_salen_en_el_orden_del_procedimiento():
    """Se cargan como vengan de la base; el orden lo manda la ley, no el INSERT."""
    ruta = ruta_de("Castilla y León", HITOS)

    assert [h.nombre for h in ruta.hitos] == [
        "autorizacion_previa", "autorizacion_construccion", "autorizacion_explotacion",
    ]


def test_cada_hito_dice_que_hay_que_entregar():
    ruta = ruta_de("Castilla y León", HITOS)

    entregables = [e.nombre for e in ruta.hitos[0].entregables]
    assert "proyecto_basico" in entregables
    assert "fondos_propios" in entregables


def test_el_plazo_total_legal_es_la_suma_de_las_fases():
    ruta = ruta_de("Castilla y León", HITOS)

    assert ruta.plazo_legal_meses == 10  # 6 + 3 + 1


def test_el_total_avisa_de_que_es_una_suma_y_no_una_cifra_de_la_ley():
    """Ninguna norma dice '10 meses'. Presentarlo como si lo dijera sería falsearla."""
    ruta = ruta_de("Castilla y León", HITOS)

    assert "suma" in ruta.aviso_del_total.lower()


def test_una_comunidad_sin_hitos_cargados_no_inventa_una_ruta():
    ruta = ruta_de("Canarias", HITOS)

    assert ruta.hitos == []
    assert ruta.plazo_legal_meses is None


# ---------------------------------------------------------------------------
# Lo legal frente a lo real
# ---------------------------------------------------------------------------

def test_sin_datos_medidos_el_plazo_real_no_se_inventa():
    ruta = ruta_de("Castilla y León", HITOS)

    assert ruta.plazo_real_meses is None


def test_el_plazo_real_medido_se_muestra_junto_al_legal_sin_sustituirlo():
    """Extremadura: 'Mares 21' tardó 32 meses donde la ley da 3. Las dos cifras importan."""
    medidos = {"autorizacion_previa": {"mediana_meses": 32, "casos": 14, "fiable": True}}
    ruta = ruta_de("Castilla y León", HITOS, medidos=medidos)

    previa = ruta.hitos[0]
    assert previa.plazo_legal_meses == 6
    assert previa.plazo_real_meses == 32


def test_un_plazo_real_medido_sobre_pocos_casos_se_marca_como_no_fiable():
    medidos = {"autorizacion_previa": {"mediana_meses": 20, "casos": 3, "fiable": False}}
    ruta = ruta_de("Castilla y León", HITOS, medidos=medidos)

    assert ruta.hitos[0].plazo_real_fiable is False


def test_el_total_real_solo_suma_lo_que_esta_medido_y_dice_cuanto_le_falta():
    """Sumar 32 reales + 3 legales + 1 legal daría un total que no es ni una cosa ni otra."""
    medidos = {"autorizacion_previa": {"mediana_meses": 32, "casos": 14, "fiable": True}}
    ruta = ruta_de("Castilla y León", HITOS, medidos=medidos)

    assert ruta.plazo_real_meses == 32
    assert ruta.hitos_sin_medir == ["autorizacion_construccion", "autorizacion_explotacion"]


def test_un_hito_sin_fundamento_legal_no_se_admite():
    with pytest.raises(ValueError, match="norma"):
        Hito(comunidad="Aragón", nombre="inventado", orden=1, norma="", articulo="")


# ---------------------------------------------------------------------------
# Hitos alternativos: caminos que se excluyen entre sí
# ---------------------------------------------------------------------------
#
# En Aragón la eólica va por un procedimiento conjunto de 6 meses (Decreto-ley 2/2016) y
# la no eólica por dos autorizaciones de 3 meses (Ley 1/2021). Son caminos ALTERNATIVOS.
# Sumarlos daría 12 meses, que no es el plazo de nadie.

EOLICO_ARAGON = Hito(
    comunidad="Aragón", nombre="conjunta_eolica", orden=1, plazo_legal_meses=6,
    norma="DL 2/2016", articulo="art. 15.4", aplica_a=("EOL",),
)
SOLAR_ARAGON = Hito(
    comunidad="Aragón", nombre="previa_no_eolica", orden=1, plazo_legal_meses=3,
    norma="Ley 1/2021", articulo="art. 62.4", aplica_a=("FV",),
)
COMUN_ARAGON = Hito(
    comunidad="Aragón", nombre="explotacion", orden=9, plazo_legal_meses=1,
    norma="Ley 1/2021", articulo="art. 63",
)
ARAGON = [EOLICO_ARAGON, SOLAR_ARAGON, COMUN_ARAGON]


def test_una_fotovoltaica_no_recorre_los_hitos_de_la_eolica():
    ruta = ruta_de("Aragón", ARAGON, tecnologia="FV")

    assert [h.nombre for h in ruta.hitos] == ["previa_no_eolica", "explotacion"]
    assert ruta.plazo_legal_meses == 4  # 3 + 1, no 3 + 6 + 1


def test_un_parque_eolico_recorre_los_suyos():
    ruta = ruta_de("Aragón", ARAGON, tecnologia="EOL")

    assert [h.nombre for h in ruta.hitos] == ["conjunta_eolica", "explotacion"]
    assert ruta.plazo_legal_meses == 7


def test_los_hitos_sin_tecnologia_valen_para_todos():
    """La puesta en servicio la recorre cualquiera; no es de nadie en particular."""
    for tecnologia in ("FV", "EOL", "BESS"):
        ruta = ruta_de("Aragón", ARAGON, tecnologia=tecnologia)

        assert "explotacion" in [h.nombre for h in ruta.hitos]


def test_sin_decir_la_tecnologia_se_devuelven_todos_los_caminos_y_se_avisa():
    """Devolver un total sumando caminos alternativos sería un plazo que no existe."""
    ruta = ruta_de("Aragón", ARAGON)

    assert len(ruta.hitos) == 3
    assert ruta.hay_caminos_alternativos is True
    assert ruta.plazo_legal_meses is None


# ---------------------------------------------------------------------------
# Hitos que corren DENTRO de otro, no después
# ---------------------------------------------------------------------------
#
# La Comunitat Valenciana da 10 meses para resolver, y la información pública, las
# consultas y el informe de paisaje transcurren DENTRO de ese plazo. Sumarlos al total
# daría 13 meses donde la ley da 10, e inflaría el cronograma de quien planifica.

RESOLUCION = Hito(
    comunidad="Comunidad Valenciana", nombre="resolucion", orden=4, plazo_legal_meses=10,
    norma="DL 14/2020", articulo="art. 33.1",
)
PUBLICA = Hito(
    comunidad="Comunidad Valenciana", nombre="informacion_publica", orden=2,
    plazo_legal_meses=1, norma="DL 14/2020", articulo="art. 23.1",
    dentro_de="resolucion",
)
PAISAJE = Hito(
    comunidad="Comunidad Valenciana", nombre="informe_paisaje", orden=3,
    plazo_legal_meses=1, norma="DL 14/2020", articulo="art. 25.1",
    dentro_de="resolucion",
)
ADMISION = Hito(
    comunidad="Comunidad Valenciana", nombre="admision", orden=1, plazo_legal_meses=2,
    norma="DL 14/2020", articulo="art. 22.6",
)
VALENCIA = [RESOLUCION, PUBLICA, PAISAJE, ADMISION]


def test_un_hito_que_corre_dentro_de_otro_no_se_suma_al_total():
    ruta = ruta_de("Comunidad Valenciana", VALENCIA)

    assert ruta.plazo_legal_meses == 12  # 2 admisión + 10 resolución, no 14


def test_los_hitos_internos_siguen_apareciendo_en_la_ruta():
    """No se suman, pero el promotor tiene que saber que existen y qué entrega en ellos."""
    ruta = ruta_de("Comunidad Valenciana", VALENCIA)

    assert "informacion_publica" in [h.nombre for h in ruta.hitos]


def test_se_puede_saber_que_hitos_corren_dentro_de_cual():
    ruta = ruta_de("Comunidad Valenciana", VALENCIA)

    assert ruta.hitos_internos_de("resolucion") == ["informacion_publica", "informe_paisaje"]


def test_un_hito_que_suspende_el_plazo_de_otro_se_marca_y_si_suma():
    """La evaluación ambiental valenciana PARA el reloj de los 10 meses: se suma aparte."""
    ambiental = Hito(
        comunidad="Comunidad Valenciana", nombre="ambiental", orden=3, plazo_legal_meses=2,
        norma="DL 14/2020", articulo="art. 26.2", suspende="resolucion",
    )
    ruta = ruta_de("Comunidad Valenciana", VALENCIA + [ambiental])

    assert ruta.plazo_legal_meses == 14  # 2 + 10 + 2 de suspensión
