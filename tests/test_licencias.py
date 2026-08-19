"""Qué se puede hacer legalmente con cada dato, y con qué cláusula en la mano.

Un motor que redistribuye datos por suscripción tiene un riesgo que no se parece a ninguno
de los demás del proyecto: los fallos técnicos se ven en una consulta, y este no se ve
hasta que llega una revocación de licencia o una reclamación. Consultar un dato y
revenderlo transformado son cosas distintas, y la diferencia está escrita en cláusulas
concretas que hay que poder enseñar.

Por eso cada permiso viaja con **su cita literal, su referencia y su fecha de consulta**.
Un «sí se puede» sin artículo detrás vale lo mismo que una TIR inventada: tiene el aspecto
de un dato y es una opinión.

Y la regla que gobierna el módulo entero: **el silencio no autoriza**. Una fuente sin
licencia registrada no se responde «permitido», se responde «no consta», que es lo único
cierto.
"""

import pytest

from grid_core.calidad.licencias import (
    LICENCIAS,
    fuentes_sin_licencia,
    licencia_de,
    puedo,
)

pytestmark = pytest.mark.db


# ---------------------------------------------------------------------------
# Cada permiso trae su cita
# ---------------------------------------------------------------------------

def test_toda_clausula_lleva_el_texto_literal_de_la_licencia():
    """Sin el literal no se puede contrastar: habría que creerme."""
    for lic in LICENCIAS:
        for clausula in lic.clausulas:
            assert clausula.literal.strip()


def test_toda_clausula_dice_de_que_parte_del_documento_sale():
    """«Lo dice la licencia» no basta: hay que poder ir al apartado."""
    for lic in LICENCIAS:
        for clausula in lic.clausulas:
            assert clausula.referencia.strip()


def test_toda_licencia_trae_su_url_y_la_fecha_en_que_se_leyo():
    """Una licencia puede cambiar; sin fecha de consulta no se sabe si la nuestra es vieja."""
    for lic in LICENCIAS:
        assert lic.url.startswith("http")
        assert lic.consultada_en


def test_toda_licencia_cubre_fuentes_que_existen_de_verdad():
    """Una licencia que ampara una fuente inexistente no ampara nada, y no se nota.

    Es el fallo de siempre con otro disfraz: el registro parece más completo de lo que
    está, porque cuenta permisos que no cuelgan de ningún dato real.
    """
    from grid_core.calidad.licencias import LICENCIAS
    from grid_core.calidad.procedencia import FUENTES

    reales = {f.clave for f in FUENTES}
    for lic in LICENCIAS:
        huerfanas = [f for f in lic.fuentes if f not in reales]
        assert not huerfanas, f"{lic.clave} dice cubrir fuentes que no existen: {huerfanas}"


def test_una_licencia_sin_fuentes_no_cuenta_como_cobertura():
    """Se puede leer una licencia ANTES de tener el ingestor, y eso está bien.

    Lo que no puede pasar es que una licencia leída por adelantado infle el recuento y
    parezca que cubre datos que todavía no existen.
    """
    from grid_core.calidad.licencias import LICENCIAS, licencia_de

    for lic in LICENCIAS:
        if not lic.fuentes:
            assert all(licencia_de(f) is not lic for f in ("capacidad_rdt", "edificios_catastro"))


def test_solo_se_marca_verificada_la_que_alguien_leyo_de_verdad():
    """Verificada significa «se leyó el texto oficial», no «lo dice una web que lo resume»."""
    for lic in LICENCIAS:
        if lic.verificada:
            assert lic.clausulas, f"{lic.clave} dice verificada pero no trae ni una cláusula"


# ---------------------------------------------------------------------------
# La consulta que hará el conector antes de exponer un dato
# ---------------------------------------------------------------------------

def test_responde_si_se_puede_usar_comercialmente_un_dato():
    respuesta = puedo("edificios_catastro", "uso_comercial")

    assert respuesta.permitido in ("si", "no", "condicionado", "no_consta")


def test_la_respuesta_viene_con_la_clausula_que_la_sostiene():
    respuesta = puedo("edificios_catastro", "uso_comercial")

    assert respuesta.literal
    assert respuesta.referencia


def test_el_catastro_permite_el_uso_comercial_pero_condicionado():
    """La licencia lo autoriza solo sobre información transformada, no sobre la original."""
    respuesta = puedo("edificios_catastro", "uso_comercial")

    assert respuesta.permitido == "condicionado"
    assert "transform" in respuesta.condicion.lower()


def test_el_catastro_prohibe_redistribuir_la_informacion_original():
    """Difundir el polígono crudo por internet está expresamente fuera de la licencia."""
    respuesta = puedo("edificios_catastro", "redistribucion_original")

    assert respuesta.permitido == "no"


def test_el_catastro_prohibe_llamarlo_cartografia_catastral():
    """Es causa expresa de revocación, y es lo más fácil de pisar sin querer."""
    respuesta = puedo("edificios_catastro", "denominacion")

    assert respuesta.permitido == "no"
    assert "catastral" in respuesta.literal.lower()


# ---------------------------------------------------------------------------
# El silencio no autoriza
# ---------------------------------------------------------------------------

def test_una_fuente_sin_licencia_registrada_no_dice_que_si():
    """El error caro sería que «no lo he mirado» se leyera como «adelante»."""
    respuesta = puedo("capacidad_rdt", "redistribucion_original")

    assert respuesta.permitido != "si"


def test_una_materia_no_recogida_en_la_licencia_responde_no_consta():
    respuesta = puedo("edificios_catastro", "cesion_a_terceros_de_datos_personales")

    assert respuesta.permitido == "no_consta"


def test_no_consta_explica_que_significa_para_que_nadie_lo_lea_como_permiso():
    respuesta = puedo("capacidad_rdt", "uso_comercial")

    assert respuesta.aviso
    assert "no" in respuesta.aviso.lower()


def test_se_puede_saber_que_fuentes_siguen_sin_licencia_verificada():
    """La lista de deberes pendientes tiene que salir del sistema, no de mi memoria."""
    pendientes = fuentes_sin_licencia()

    assert isinstance(pendientes, list)
    assert all(isinstance(f, str) for f in pendientes)


def test_el_catastro_ya_no_esta_entre_las_pendientes():
    assert "edificios_catastro" not in fuentes_sin_licencia()


# ---------------------------------------------------------------------------
# Todo esto vive en la base, no solo en el código
# ---------------------------------------------------------------------------

def test_las_licencias_se_cargan_en_la_base_con_sus_clausulas():
    from grid_core.calidad.licencias import cargar_licencias
    from grid_core.db import conectar

    with conectar() as conn:
        resumen = cargar_licencias(conn)
        conn.commit()

        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM licencia.clausula")
            assert cur.fetchone()[0] == resumen.clausulas


def test_desde_la_base_se_puede_ir_del_dato_a_su_licencia():
    """La pregunta real del conector: «este dato que voy a servir, ¿de qué licencia cuelga?»"""
    from grid_core.calidad.licencias import cargar_licencias
    from grid_core.db import conectar

    with conectar() as conn:
        cargar_licencias(conn)
        conn.commit()

        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT l.nombre, c.literal
                FROM licencia.fuente f
                JOIN licencia.licencia l ON l.clave = f.licencia
                JOIN licencia.clausula c ON c.licencia = l.clave
                WHERE f.fuente = %s AND c.materia = %s
                """,
                ("edificios_catastro", "uso_comercial"),
            )
            assert cur.fetchone() is not None


def test_licencia_de_devuelve_el_documento_entero_de_una_fuente():
    lic = licencia_de("edificios_catastro")

    assert lic is not None
    assert lic.titular


# ---------------------------------------------------------------------------
# Las otras fuentes: cada titular decide distinto
# ---------------------------------------------------------------------------

def test_las_capas_del_miteco_se_pueden_reutilizar_citando_la_fuente():
    """Su aviso legal es mucho más abierto que el del Catastro: conviene no confundirlos."""
    respuesta = puedo("capas_territoriales", "redistribucion_original")

    assert respuesta.permitido == "condicionado"
    assert "fuente" in respuesta.condicion.lower()


def test_el_miteco_obliga_a_citar_la_fuente():
    respuesta = puedo("capas_territoriales", "atribucion")

    assert respuesta.permitido == "condicionado"


def test_el_aviso_de_red_electrica_no_autoriza_el_uso_comercial():
    """Es el dato central del sistema y su aviso legal es el más restrictivo de todos."""
    respuesta = puedo("capacidad_rdt", "uso_comercial")

    assert respuesta.permitido == "no"
    assert "comercial" in respuesta.literal.lower()


# ---------------------------------------------------------------------------
# Lo que queda sin resolver tiene que verse
# ---------------------------------------------------------------------------

def test_una_licencia_puede_declarar_lo_que_queda_sin_resolver():
    """Verificar el texto y entender sus consecuencias no son lo mismo.

    El aviso legal de una web y el régimen de una publicación obligada por norma pueden
    no coincidir, y esa duda no se resuelve leyendo más veces el mismo párrafo.
    """
    from grid_core.calidad.licencias import cuestiones_abiertas

    abiertas = cuestiones_abiertas()

    assert isinstance(abiertas, list)


def test_la_duda_sobre_la_capacidad_de_red_esta_registrada():
    """Si esto se olvida, el sistema entero se apoya en un dato con la licencia en duda."""
    from grid_core.calidad.licencias import cuestiones_abiertas

    asuntos = " ".join(c["asunto"] for c in cuestiones_abiertas())

    assert "capacidad" in asuntos.lower()


def test_cada_cuestion_abierta_dice_a_quien_hay_que_preguntar():
    """Una duda sin destinatario se queda abierta para siempre."""
    from grid_core.calidad.licencias import cuestiones_abiertas

    for cuestion in cuestiones_abiertas():
        assert cuestion["preguntar_a"]


def test_una_licencia_con_dudas_no_se_presenta_como_asunto_cerrado():
    """El aviso tiene que llevar la duda encima, donde se lee el permiso."""
    respuesta = puedo("capacidad_rdt", "uso_comercial")

    assert "duda" in respuesta.aviso.lower() or "abierta" in respuesta.aviso.lower()
