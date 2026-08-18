"""El dictamen: todo lo que hay que saber de un proyecto, en un sitio.

Es la pieza que junta las capas que hasta ahora vivían separadas: qué prohíbe la comunidad,
qué exige la red por el tamaño, si se puede expropiar el suelo, y qué ventanas hay abiertas.
Ninguna de esas respuestas sirve sola. Un abogado con el BOE delante no ve la categoría de
red; un ingeniero con el mapa de nudos no ve que en La Rioja hay suelo donde no se puede.

Dos reglas gobiernan el diseño:

- **Los avisos van ordenados por gravedad.** Lo que impide hacer el proyecto va primero;
  lo que solo lo encarece, después. Mezclarlos haría que un canon del 1% pareciera tan
  grave como una prohibición.

- **Lo que no se sabe se dice.** Si una respuesta es una laguna legal, el dictamen la marca
  como laguna, no elige por su cuenta.
"""

import pytest

from grid_core.analisis.dictamen import dictamen_de


# ---------------------------------------------------------------------------
# Lo que impide hacer el proyecto
# ---------------------------------------------------------------------------

def test_un_bess_greenfield_avisa_de_que_no_hay_palanca_sobre_el_suelo():
    """El hallazgo del día tiene que llegar a quien decide, no quedarse en un JSON."""
    d = dictamen_de(comunidad="Castilla y León", tecnologia="BESS",
                    potencia_mw=10, tension_kv=45)

    suelo = [a for a in d.avisos if "expropiar" in a.titulo.lower()]
    assert suelo
    # No es "bloqueante": no impide el proyecto, obliga a cerrar el suelo por acuerdo.
    assert suelo[0].gravedad == "atencion"


def test_una_fotovoltaica_no_recibe_ese_aviso():
    d = dictamen_de(comunidad="Castilla y León", tecnologia="FV",
                    potencia_mw=10, tension_kv=45)

    assert not [a for a in d.avisos if "no puede expropiar" in a.titulo.lower()]


def test_la_fotovoltaica_si_recibe_el_del_umbral_de_acuerdos():
    """Desde 2026 hay que tener la mitad del suelo antes de pedir la expropiación."""
    d = dictamen_de(comunidad="Castilla y León", tecnologia="FV",
                    potencia_mw=10, tension_kv=45)

    umbral = [a for a in d.avisos if "acuerdo" in a.titulo.lower()]
    assert umbral
    assert "50" in umbral[0].detalle


def test_en_cataluna_el_umbral_que_se_avisa_es_el_autonomico():
    d = dictamen_de(comunidad="Cataluña", tecnologia="FV",
                    potencia_mw=10, tension_kv=45)

    umbral = [a for a in d.avisos if "acuerdo" in a.titulo.lower()]
    assert "85" in umbral[0].detalle


def test_las_condiciones_bloqueantes_de_la_comunidad_aparecen():
    """La Rioja prohíbe fotovoltaica en el paisaje del vino: eso va primero."""
    d = dictamen_de(comunidad="La Rioja", tecnologia="FV",
                    potencia_mw=10, tension_kv=45)

    assert any(a.gravedad == "bloqueante" for a in d.avisos)


def test_cada_aviso_conserva_su_norma_y_su_articulo():
    """Un aviso sin norma detrás no se puede defender delante de nadie."""
    d = dictamen_de(comunidad="Galicia", tecnologia="FV",
                    potencia_mw=20, tension_kv=132)

    for a in d.avisos:
        assert a.norma, f"aviso sin norma: {a.titulo}"


# ---------------------------------------------------------------------------
# Lo que cuesta dinero
# ---------------------------------------------------------------------------

def test_se_avisa_de_la_categoria_de_red_que_le_toca():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=20, tension_kv=45)

    assert d.categoria_red == "C"


def test_conectar_en_alta_tension_lo_convierte_en_tipo_d():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=20, tension_kv=132)

    assert d.categoria_red == "D"


def test_se_avisa_del_escalon_de_los_quince_megavatios():
    """No cambia la letra pero sí el presupuesto: por eso hace falta decirlo."""
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=20, tension_kv=45)

    reactiva = [a for a in d.avisos if "reactiva" in a.titulo.lower()]
    assert reactiva
    assert reactiva[0].gravedad == "coste"


def test_un_proyecto_pequeno_no_cruza_ese_escalon():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=10, tension_kv=45)

    assert not [a for a in d.avisos if "reactiva" in a.titulo.lower()]


def test_se_avisa_del_salto_de_categoria_si_esta_cerca_del_umbral():
    """Entre 4,9 y 5,1 MW hay seis requisitos de diferencia: merece decirse."""
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=5.2, tension_kv=45)

    assert any("umbral" in a.titulo.lower() or "5 MW" in a.detalle for a in d.avisos)


# ---------------------------------------------------------------------------
# Las ventanas: lo que se puede aprovechar y caduca
# ---------------------------------------------------------------------------

def test_una_fotovoltaica_pequena_ve_la_ventana_del_autoconsumo():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=4, tension_kv=20)

    ventanas = [a for a in d.avisos if a.gravedad == "ventana"]
    assert any("5.000" in a.detalle or "5000" in a.detalle for a in ventanas)


def test_una_fotovoltaica_grande_no_la_ve():
    """El radio de 5.000 m tiene tope de 5 MW."""
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=30, tension_kv=132)

    assert not [a for a in d.avisos
                if a.gravedad == "ventana" and "5.000" in a.detalle]


def test_la_ventana_de_concurso_avisa_de_su_caducidad():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=4, tension_kv=20)

    concurso = [a for a in d.avisos if "concurso" in a.titulo.lower()]
    assert concurso
    assert "2028" in concurso[0].detalle


# ---------------------------------------------------------------------------
# Cómo se lee el dictamen
# ---------------------------------------------------------------------------

def test_los_avisos_van_ordenados_por_gravedad():
    """Lo que impide el proyecto, primero. Lo que lo encarece, después."""
    d = dictamen_de(comunidad="La Rioja", tecnologia="BESS",
                    potencia_mw=20, tension_kv=45)

    gravedades = [a.gravedad for a in d.avisos]
    orden = {"bloqueante": 0, "coste": 1, "ventana": 2, "atencion": 3}
    assert gravedades == sorted(gravedades, key=lambda g: orden[g])


def test_el_dictamen_dice_si_hay_algo_que_impida_el_proyecto():
    con_bloqueo = dictamen_de(comunidad="La Rioja", tecnologia="BESS",
                              potencia_mw=20, tension_kv=45)

    assert con_bloqueo.hay_bloqueantes is True


def test_una_laguna_legal_se_marca_como_tal_y_no_se_resuelve():
    """El híbrido de baterías: la ley estatal no dice si puede expropiar."""
    d = dictamen_de(comunidad="Aragón", tecnologia="BESS_HIB",
                    potencia_mw=20, tension_kv=45)

    lagunas = [a for a in d.avisos if a.gravedad == "atencion" and "laguna" in a.detalle.lower()]
    assert lagunas


def test_una_comunidad_desconocida_revienta_en_vez_de_dictaminar_a_medias():
    """Dictaminar sin la normativa de esa comunidad sería peor que fallar."""
    with pytest.raises(Exception):
        dictamen_de(comunidad="Baviera", tecnologia="FV",
                    potencia_mw=10, tension_kv=45)


def test_el_dictamen_no_inventa_ningun_coste():
    d = dictamen_de(comunidad="Aragón", tecnologia="FV",
                    potencia_mw=20, tension_kv=132)

    assert d.coste_estimado_eur is None


# ---------------------------------------------------------------------------
# Absoluto frente a condicionado: la distinción que evita descartar nudos buenos
# ---------------------------------------------------------------------------

def test_no_poder_expropiar_no_depende_de_donde_este_el_proyecto():
    """Es propiedad de la tecnología: mover el proyecto a otro nudo no lo arregla."""
    d = dictamen_de(comunidad="Castilla y León", tecnologia="BESS",
                    potencia_mw=10, tension_kv=45)

    aviso = [a for a in d.avisos if "expropiar" in a.titulo.lower()][0]
    assert aviso.condicionado_a_ubicacion is False


def test_una_prohibicion_de_emplazamiento_esta_condicionada_a_donde_caiga():
    """La Rioja prohíbe en el paisaje del vino, no en toda La Rioja."""
    d = dictamen_de(comunidad="La Rioja", tecnologia="FV",
                    potencia_mw=10, tension_kv=45)

    ubicacion = [a for a in d.avisos
                 if a.gravedad == "bloqueante" and "ubicacion" in a.titulo]
    assert ubicacion
    assert all(a.condicionado_a_ubicacion for a in ubicacion)


def test_hoy_ningun_aviso_descarta_un_nudo_por_si_solo():
    """Se probó lo contrario contra datos reales y tiraba 1.170 nudos de 1.371.

    Lo que la ley dice son requisitos y alertas, no descartes geográficos. El descarte
    por emplazamiento lo decide el cruce con capas territoriales, no el dictamen.
    """
    bess = dictamen_de(comunidad="La Rioja", tecnologia="BESS",
                       potencia_mw=10, tension_kv=45)
    fv = dictamen_de(comunidad="La Rioja", tecnologia="FV",
                     potencia_mw=10, tension_kv=45)

    assert not bess.bloqueantes_absolutos
    assert not fv.bloqueantes_absolutos
    # Pero lo que hay que comprobar sobre el terreno sigue señalado.
    assert fv.bloqueantes_a_comprobar


# ---------------------------------------------------------------------------
# El nombre de la comunidad: donde el cruce fallaba en silencio
# ---------------------------------------------------------------------------

def test_acepta_el_nombre_largo_de_la_comunidad():
    """Los nudos guardan «Comunidad de Madrid» y la normativa «Madrid».

    Sin canonizar, el cruce fallaba EN SILENCIO: 197 nudos aparecían como si no
    tuviéramos su normativa, cuando la teníamos entera. Se vio usando el buscador, no
    en los tests, porque los tests escribían el nombre canónico a mano.
    """
    d = dictamen_de(comunidad="Comunidad de Madrid", tecnologia="FV",
                    potencia_mw=20, tension_kv=45)

    assert d.comunidad == "Madrid"
    assert d.avisos


@pytest.mark.parametrize("nombre,esperado", [
    ("Principado de Asturias", "Asturias"),
    ("Región de Murcia", "Murcia"),
    ("Comunidad Foral de Navarra", "Navarra"),
    ("Illes Balears", "Islas Baleares"),
])
def test_todas_las_variantes_del_nombre_encuentran_su_normativa(nombre, esperado):
    d = dictamen_de(comunidad=nombre, tecnologia="FV", potencia_mw=20, tension_kv=45)

    assert d.comunidad == esperado
