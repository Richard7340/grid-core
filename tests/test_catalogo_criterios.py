"""El catálogo de lo que el motor sabe mirar, y de qué está cargado de verdad.

Sin esto no se puede configurar nada, porque nadie sabe qué hay para elegir. Es la pieza
que convierte el motor en algo parecido a PVSyst: entras, ves todas las variables que
intervienen, y decides cuáles discriminan en TU búsqueda.

Tres exigencias que gobiernan el diseño:

- **Distinguir lo que decide de lo que informa.** De todo lo que hemos cargado, lo que
  convierte un sí en un no es poco y muy concreto. Mezclarlo con lo que solo acompaña haría
  creer que todo pesa igual.

- **La cobertura se mide, no se declara.** Un criterio con el 3% de los datos cargados no
  sirve para filtrar aunque esté impecablemente definido, y quien configura tiene derecho a
  saberlo antes de apoyarse en él.

- **Cada criterio dice de dónde sale.** Un filtro cuyo origen no se puede rastrear no se
  puede defender ni corregir.
"""

import pytest

from grid_core.motor.catalogo import (
    Configuracion, criterio, criterios, criterios_de_familia, familias,
)


# ---------------------------------------------------------------------------
# Qué sabe mirar el motor
# ---------------------------------------------------------------------------

def test_el_catalogo_cubre_las_familias_del_sistema():
    """Red, jurídico, técnico y territorial: las capas que hemos construido."""
    assert {"red", "juridico", "tecnico", "territorial"} <= set(familias())


def test_cada_criterio_dice_de_donde_sale_el_dato():
    for c in criterios():
        assert c.fuente, f"{c.clave} no dice de dónde sale"


def test_se_distingue_lo_que_decide_de_lo_que_informa():
    """No todo pesa igual, y el que configura tiene que verlo."""
    decisivos = [c for c in criterios() if c.discrimina]
    informativos = [c for c in criterios() if not c.discrimina]

    assert decisivos and informativos


def test_la_capacidad_del_nudo_es_un_criterio_que_decide():
    assert criterio("capacidad_nudo").discrimina is True


def test_la_categoria_de_red_informa_pero_no_descarta():
    """Ser tipo D no impide el proyecto: encarece. Descartar por eso sería falso."""
    assert criterio("categoria_red").discrimina is False


def test_los_criterios_de_una_familia_se_pueden_pedir_juntos():
    juridicos = criterios_de_familia("juridico")

    assert juridicos
    assert all(c.familia == "juridico" for c in juridicos)


def test_un_criterio_desconocido_revienta():
    with pytest.raises(KeyError):
        criterio("precio_del_pan")


# ---------------------------------------------------------------------------
# La configuración de cada usuario
# ---------------------------------------------------------------------------

def test_por_defecto_se_activan_los_que_deciden():
    config = Configuracion.por_defecto()

    assert config.activos
    assert "capacidad_nudo" in config.activos


def test_se_puede_desactivar_un_criterio():
    config = Configuracion.por_defecto().sin("capacidad_nudo")

    assert "capacidad_nudo" not in config.activos


def test_se_puede_activar_uno_que_no_venia_por_defecto():
    config = Configuracion.por_defecto().con("categoria_red")

    assert "categoria_red" in config.activos


def test_activar_algo_desconocido_revienta_en_vez_de_ignorarse():
    """Un criterio mal escrito que se ignora en silencio da una búsqueda falsa."""
    with pytest.raises(KeyError):
        Configuracion.por_defecto().con("inventado")


def test_una_configuracion_vacia_es_legitima_pero_se_avisa():
    """Sin criterios no se filtra nada, y eso hay que decirlo, no dejarlo pasar."""
    config = Configuracion(activos=frozenset())

    assert config.aviso
    assert "ningún criterio" in config.aviso.lower() or "no filtra" in config.aviso.lower()


def test_la_configuracion_se_puede_guardar_y_recuperar():
    """Cada desarrollador tiene la suya y la reutiliza mes a mes."""
    original = Configuracion.por_defecto().sin("capacidad_nudo").con("categoria_red")

    recuperada = Configuracion.desde_dict(original.como_dict())

    assert recuperada.activos == original.activos


def test_la_configuracion_por_defecto_no_incluye_lo_que_solo_informa():
    config = Configuracion.por_defecto()

    assert "categoria_red" not in config.activos


# ---------------------------------------------------------------------------
# La cobertura real: si puedo fiarme de este criterio
# ---------------------------------------------------------------------------

def test_cada_criterio_que_decide_declara_contra_que_medir_su_cobertura():
    """Sin eso no se puede comprobar la cobertura, solo prometerla."""
    for c in criterios():
        if c.discrimina and c.disponible:
            assert c.tabla_de_cobertura, f"{c.clave} no dice cómo medir su cobertura"


def test_un_criterio_sin_datos_cargados_se_puede_detectar():
    """Es la pregunta que evita construir sobre arena."""
    c = criterio("cups_centro_transformacion")

    assert c.disponible is False
    assert "no existe" in c.nota.lower() or "no publica" in c.nota.lower()


def test_el_criterio_del_centro_de_transformacion_esta_pero_desactivado():
    """Existe en la ley y es el más potente, pero el dato no es público.

    Se guarda en el catálogo, documentado, en vez de borrarlo: así nadie vuelve a
    proponerlo dentro de seis meses sin saber que ya se investigó.
    """
    c = criterio("cups_centro_transformacion")

    assert c.activo_por_defecto is False
    assert c.clave not in Configuracion.por_defecto().activos


def test_los_criterios_no_disponibles_se_pueden_listar_aparte():
    """Es la hoja de ruta de datos: lo que falta por conseguir."""
    from grid_core.motor.catalogo import criterios_no_disponibles

    pendientes = criterios_no_disponibles()

    assert pendientes
    assert all(not c.disponible for c in pendientes)
    assert all(c.nota for c in pendientes), "un pendiente sin explicación no sirve"


# ---------------------------------------------------------------------------
# Valores aportados por el usuario: que un dato ausente no rompa el motor
# ---------------------------------------------------------------------------

def test_el_usuario_puede_aportar_un_valor_que_el_sistema_no_tiene():
    """La superficie no está cargada, pero un promotor SÍ sabe cuánta tiene."""
    config = Configuracion.por_defecto().aportando("superficie_disponible", 120.0)

    assert config.valor_aportado("superficie_disponible") == 120.0


def test_aportar_un_valor_activa_el_criterio():
    """No tendría sentido aportarlo y que siguiera sin discriminar."""
    config = Configuracion.por_defecto().aportando("superficie_disponible", 120.0)

    assert "superficie_disponible" in config.activos


def test_un_criterio_sin_valor_aportado_no_devuelve_nada():
    """None y 0 dicen cosas distintas también aquí."""
    assert Configuracion.por_defecto().valor_aportado("superficie_disponible") is None


def test_no_se_puede_aportar_un_valor_a_un_criterio_inexistente():
    with pytest.raises(KeyError):
        Configuracion.por_defecto().aportando("inventado", 1.0)


def test_los_valores_aportados_se_guardan_con_la_configuracion():
    """Cada desarrollador reutiliza los suyos mes a mes."""
    original = Configuracion.por_defecto().aportando("superficie_disponible", 80.0)

    recuperada = Configuracion.desde_dict(original.como_dict())

    assert recuperada.valor_aportado("superficie_disponible") == 80.0


def test_el_aviso_distingue_lo_aportado_de_lo_que_falta():
    """Un criterio suplido por el usuario ya no es un hueco: es una hipótesis suya."""
    config = Configuracion.por_defecto().aportando("superficie_disponible", 80.0)

    assert "aportado" in config.aviso.lower() or "usuario" in config.aviso.lower()
