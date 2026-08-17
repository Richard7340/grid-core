"""El cronograma de desarrollo: las fases en orden, con sus dependencias.

Los hitos del RDL 23/2020 no son una lista suelta: van encadenados. No se puede pedir la
autorización de construcción sin tener la previa, ni esta sin la declaración de impacto
ambiental cuando el proyecto la necesita.

Eso convierte los plazos en un camino crítico: si la DIA se retrasa, todo lo que va detrás
se mueve, y la fecha de puesta en servicio con ella. Es lo que permite decirle a alguien
cuándo va a conectar de verdad, y no cuándo le gustaría.
"""

from datetime import date

import pytest

from grid_core.tramitacion.cronograma import (
    FASES_DESARROLLO,
    camino_critico,
    cronograma_de,
    fecha_limite_cod,
)


def test_las_fases_van_en_orden():
    """El orden no es decorativo: cada una depende de la anterior."""
    nombres = [f.clave for f in FASES_DESARROLLO]

    assert nombres.index("solicitud_acceso") < nombres.index("declaracion_impacto")
    assert nombres.index("declaracion_impacto") < nombres.index("autorizacion_previa")
    assert nombres.index("autorizacion_previa") < nombres.index("autorizacion_construccion")


def test_cada_fase_dice_de_quien_depende():
    for fase in FASES_DESARROLLO:
        assert fase.depende_de is None or any(
            f.clave == fase.depende_de for f in FASES_DESARROLLO
        )


def test_el_cronograma_encadena_fechas_desde_el_permiso():
    crono = cronograma_de(otorgado=date(2026, 1, 1), tecnologia="FV", potencia_mw=30)

    fechas = [f["fecha_limite"] for f in crono]
    assert fechas == sorted(fechas)


def test_un_proyecto_pequeno_se_salta_la_evaluacion_ambiental_ordinaria():
    """Por debajo del umbral no hay DIA obligatoria, y eso acorta el camino."""
    grande = cronograma_de(date(2026, 1, 1), "FV", potencia_mw=100)
    pequeno = cronograma_de(date(2026, 1, 1), "FV", potencia_mw=5)

    assert len(grande) > len(pequeno)


def test_la_fecha_tope_sale_del_ultimo_hito():
    cod = fecha_limite_cod(date(2026, 1, 1), "FV", potencia_mw=30)

    assert cod.year == 2031


def test_un_proyecto_pequeno_tiene_el_mismo_tope_que_uno_grande():
    """No es un error: el RDL da a ambos cinco años. La ley marca cuándo CADUCA el
    permiso, no cuánto se tarda, y confundirlo haría planificar con la fecha equivocada."""
    pequeno = fecha_limite_cod(date(2026, 1, 1), "FV", 5)
    grande = fecha_limite_cod(date(2026, 1, 1), "FV", 100)

    assert pequeno == grande


def test_el_camino_critico_son_las_fases_que_mueven_la_fecha_final():
    critico = camino_critico("FV", potencia_mw=100)

    assert "declaracion_impacto" in critico


def test_un_retraso_en_una_fase_critica_mueve_la_conexion():
    """Es lo que hay que poder enseñar: qué pasa si la DIA tarda seis meses más."""
    normal = fecha_limite_cod(date(2026, 1, 1), "FV", 100)
    con_retraso = fecha_limite_cod(date(2026, 1, 1), "FV", 100, retraso_meses=6)

    assert con_retraso > normal


def test_el_cronograma_arrastra_la_norma_de_cada_hito():
    """Para que el promotor sepa qué plazo es legal y cuál es estimación nuestra."""
    crono = cronograma_de(date(2026, 1, 1), "FV", 30)

    assert all(f["fuente"] for f in crono)
