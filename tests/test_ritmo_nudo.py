"""Cómo se mueve la capacidad de un nudo, y qué se puede decir con eso.

Un promotor que mira un nudo con 80 MW libres necesita algo que la foto de hoy no dice:
si esos 80 llevan dos años ahí o si hace tres meses había 300.

**La primera versión de este módulo medía una pendiente mensual, y estaba mal planteada.**
Al pasarlo por los 5.739 nudos reales salió que NINGUNO tiene tendencia lineal limpia:
1.625 nunca se mueven, 675 se mueven de forma errática y 228 a escalones. La capacidad no
se llena poco a poco; entra un proyecto de golpe, o sale. Proyectar "MW por mes" sobre eso
habría dado fechas de agotamiento que ningún nudo iba a cumplir.

Lo que sí describe la realidad es el TAMAÑO DE LOS SALTOS. Si un nudo tiene 80 MW libres y
los movimientos típicos son de 50, dos proyectos lo vacían: eso es una carrera. Si son de
2 MW, hay margen. Esa es la pregunta que de verdad se hace quien va a invertir.
"""

from grid_core.red.ritmo import movimiento_de_nudo


def _serie(valores: list[float], desde: str = "2026-01") -> list[tuple[str, float]]:
    ano, mes = (int(p) for p in desde.split("-"))
    salida = []
    for valor in valores:
        salida.append((f"{ano:04d}-{mes:02d}", valor))
        mes += 1
        if mes > 12:
            mes, ano = 1, ano + 1
    return salida


# ---------------------------------------------------------------------------
# Lo que se mueve y lo que no
# ---------------------------------------------------------------------------

def test_un_nudo_que_nunca_cambia_se_marca_como_quieto():
    m = movimiento_de_nudo(_serie([120, 120, 120, 120]))

    assert m.perfil == "quieto"
    assert m.saltos == 0


def test_cuenta_cuantas_veces_se_ha_movido_el_nudo():
    """Dos cambios reales entre cinco fotos, aunque el resto sean idénticas."""
    m = movimiento_de_nudo(_serie([200, 200, 150, 150, 90]))

    assert m.saltos == 2


def test_mide_el_tamano_tipico_de_los_movimientos():
    """Mediana y no media: un salto enorme aislado no debe definir el nudo."""
    m = movimiento_de_nudo(_serie([300, 250, 200, 150]))

    assert m.salto_tipico_mw == 50.0


def test_el_salto_tipico_usa_la_mediana_y_no_la_media():
    m = movimiento_de_nudo(_serie([300, 290, 280, 30]))  # saltos de 10, 10 y 250

    assert m.salto_tipico_mw == 10.0
    assert m.salto_mayor_mw == 250.0


# ---------------------------------------------------------------------------
# La pregunta que de verdad importa: ¿cuántos proyectos caben?
# ---------------------------------------------------------------------------

def test_dice_cuantos_movimientos_tipicos_caben_en_lo_que_queda():
    """80 MW libres con saltos típicos de 40: caben dos. Eso es una carrera."""
    m = movimiento_de_nudo(_serie([200, 160, 120, 80]))

    assert m.disponible_actual_mw == 80.0
    assert m.salto_tipico_mw == 40.0
    assert m.movimientos_que_caben == 2.0


def test_un_nudo_con_mucho_margen_no_se_marca_como_disputado():
    """500 MW libres y movimientos de 5: no hay carrera."""
    m = movimiento_de_nudo(_serie([515, 510, 505, 500]))

    assert m.disputado is False


def test_un_nudo_donde_caben_pocos_proyectos_se_marca_como_disputado():
    m = movimiento_de_nudo(_serie([200, 160, 120, 80]))

    assert m.disputado is True


def test_un_nudo_quieto_no_es_disputado_por_mucho_que_le_quede_poco():
    """Sin movimientos no hay carrera, aunque queden 5 MW."""
    m = movimiento_de_nudo(_serie([5, 5, 5, 5]))

    assert m.disputado is False
    assert m.movimientos_que_caben is None


# ---------------------------------------------------------------------------
# El sentido del movimiento
# ---------------------------------------------------------------------------

def test_distingue_un_nudo_que_pierde_de_uno_que_gana():
    perdiendo = movimiento_de_nudo(_serie([200, 160, 120, 80]))
    ganando = movimiento_de_nudo(_serie([80, 120, 160, 200]))

    assert perdiendo.perfil == "ocupandose"
    assert ganando.perfil == "liberandose"


def test_un_nudo_que_se_mueve_en_los_dos_sentidos_se_marca_como_ida_y_vuelta():
    """Sube y baja: ni se está llenando ni vaciando, hay rotación de solicitudes."""
    m = movimiento_de_nudo(_serie([100, 300, 50, 280, 90]))

    assert m.perfil == "ida_y_vuelta"


# ---------------------------------------------------------------------------
# Cuándo se niega a decir nada
# ---------------------------------------------------------------------------

def test_con_menos_de_tres_fotos_no_se_caracteriza_el_nudo():
    m = movimiento_de_nudo(_serie([200, 100]))

    assert m.perfil == "sin_datos"
    assert m.disputado is False


def test_nunca_afirma_por_que_se_movio_la_capacidad():
    m = movimiento_de_nudo(_serie([200, 160, 120, 80]))

    assert m.causa is None
    assert "boletín" in m.aviso or "boletin" in m.aviso.lower()
