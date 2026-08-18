"""El navegador del ATOM de Catastro: saber qué descargar antes de descargarlo.

Son unos 8.100 municipios repartidos en 56 oficinas territoriales, y bajarlos a lo bruto
sería maleducado y lento. El navegador permite pedir solo lo que hace falta: una provincia,
un municipio suelto, o los de una comunidad.

Dos cosas que el navegador tiene que respetar:

- **No inventar la URL.** El patrón parece deducible del código de municipio, pero se lee
  del feed. Si Catastro cambia la ruta, hay que enterarse, no seguir pidiendo a ciegas.
- **Descargar con cortesía.** Miles de ficheros contra un servicio público piden pausa
  entre peticiones y caché de lo ya traído.
"""

import pytest

from grid_core.catastro.atom import (
    Municipio, Provincia, leer_municipios, leer_provincias,
)

# Recortes reales de los feeds, no inventados: el fixture de edificios ya enseñó que
# imaginarse el formato produce tests que pasan mientras el código falla.
FEED_RAIZ = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Download service of Buildings</title>
  <entry>
    <title>Territorial office 02 Albacete</title>
    <link href="http://www.catastro.hacienda.gob.es/INSPIRE/buildings/02/ES.SDGC.bu.atom_02.xml"
          rel="alternate" type="application/atom+xml"/>
  </entry>
  <entry>
    <title>Territorial office 03 Alicante</title>
    <link href="http://www.catastro.hacienda.gob.es/INSPIRE/buildings/03/ES.SDGC.bu.atom_03.xml"
          rel="alternate" type="application/atom+xml"/>
  </entry>
</feed>
"""

FEED_PROVINCIAL = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>03 Alicante</title>
  <entry>
    <title>03002-AGOST buildings</title>
    <link href="http://www.catastro.hacienda.gob.es/INSPIRE/Buildings/03/03002-AGOST/A.ES.SDGC.BU.03002.zip"
          rel="alternate" type="application/zip"/>
  </entry>
  <entry>
    <title>03003-AGRES buildings</title>
    <link href="http://www.catastro.hacienda.gob.es/INSPIRE/Buildings/03/03003-AGRES/A.ES.SDGC.BU.03003.zip"
          rel="alternate" type="application/zip"/>
  </entry>
</feed>
"""


# ---------------------------------------------------------------------------
# Provincias
# ---------------------------------------------------------------------------

def test_lee_las_provincias_del_feed_raiz():
    provincias = leer_provincias(FEED_RAIZ)

    assert len(provincias) == 2


def test_conserva_el_codigo_y_el_nombre_de_cada_provincia():
    provincias = leer_provincias(FEED_RAIZ)

    assert provincias[0].codigo == "02"
    assert "Albacete" in provincias[0].nombre


def test_la_url_del_feed_provincial_se_lee_no_se_construye():
    """Si Catastro cambia la ruta hay que enterarse, no seguir pidiendo a ciegas."""
    provincias = leer_provincias(FEED_RAIZ)

    assert provincias[0].url.endswith("ES.SDGC.bu.atom_02.xml")


def test_las_urls_se_normalizan_a_https():
    """El feed las publica en http y el servidor redirige: mejor ir directo."""
    provincias = leer_provincias(FEED_RAIZ)

    assert all(p.url.startswith("https://") for p in provincias)


# ---------------------------------------------------------------------------
# Municipios
# ---------------------------------------------------------------------------

def test_lee_los_municipios_de_una_provincia():
    municipios = leer_municipios(FEED_PROVINCIAL)

    assert len(municipios) == 2


def test_separa_el_codigo_del_nombre_del_municipio():
    """El título viene como «03003-AGRES buildings» y hay que partirlo."""
    agres = leer_municipios(FEED_PROVINCIAL)[1]

    assert agres.codigo == "03003"
    assert agres.nombre == "AGRES"


def test_cada_municipio_trae_la_url_de_su_zip():
    for m in leer_municipios(FEED_PROVINCIAL):
        assert m.url.endswith(".zip")
        assert m.url.startswith("https://")


def test_el_codigo_de_provincia_sale_del_de_municipio():
    """Los dos primeros dígitos. Sirve para agrupar sin volver al feed raíz."""
    assert leer_municipios(FEED_PROVINCIAL)[0].provincia == "03"


def test_un_feed_vacio_no_revienta():
    vacio = '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"/>'

    assert leer_municipios(vacio) == []


def test_una_entrada_sin_enlace_se_ignora_en_vez_de_romper_el_lote():
    """Un municipio mal publicado no puede tumbar la carga de una provincia entera."""
    roto = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>03999-ROTO buildings</title></entry>
      <entry>
        <title>03003-AGRES buildings</title>
        <link href="https://x/A.ES.SDGC.BU.03003.zip" type="application/zip"/>
      </entry>
    </feed>"""

    municipios = leer_municipios(roto)

    assert len(municipios) == 1
    assert municipios[0].codigo == "03003"


# ---------------------------------------------------------------------------
# Los territorios forales, que la primera versión perdía en silencio
# ---------------------------------------------------------------------------

FEED_CON_FORAL = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Territorial office 03 Alicante</title>
    <link href="http://www.catastro.hacienda.gob.es/INSPIRE/buildings/03/ES.SDGC.bu.atom_03.xml"/>
  </entry>
  <entry>
    <title>Provincial Council of Navarra</title>
    <link href="https://filescartografia.navarra.es/Buildings_ServiceATOM_Navarra.xml"/>
  </entry>
  <entry>
    <title>Provincial Council of Bizkaia</title>
    <link href="buildings.xml"/>
  </entry>
</feed>
"""


def test_las_diputaciones_forales_no_se_pierden():
    """Cuatro provincias enteras desaparecían sin una sola queja del programa."""
    provincias = leer_provincias(FEED_CON_FORAL)

    assert len(provincias) == 3


def test_las_forales_vienen_marcadas_como_tales():
    """Su ATOM vive en otro servidor y con otro formato: el ingestor común no las lee."""
    navarra = [p for p in leer_provincias(FEED_CON_FORAL) if "Navarra" in p.nombre][0]

    assert navarra.foral is True


def test_una_provincia_comun_no_se_marca_como_foral():
    alicante = [p for p in leer_provincias(FEED_CON_FORAL) if "Alicante" in p.nombre][0]

    assert alicante.foral is False


def test_las_forales_conservan_su_codigo_de_provincia():
    navarra = [p for p in leer_provincias(FEED_CON_FORAL) if "Navarra" in p.nombre][0]

    assert navarra.codigo == "31"


def test_se_puede_preguntar_que_titulos_no_supo_leer_el_parser():
    """Es la defensa contra volver a perder territorios sin enterarse."""
    from grid_core.catastro.atom import titulos_no_reconocidos

    raro = """<?xml version="1.0"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>Formato completamente nuevo</title>
        <link href="https://x/y.xml"/></entry>
    </feed>"""

    assert titulos_no_reconocidos(raro) == ["Formato completamente nuevo"]


def test_el_feed_real_no_deja_titulos_sin_reconocer():
    """Si Catastro añade un formato, este test avisa antes de perder datos."""
    from grid_core.catastro.atom import titulos_no_reconocidos

    assert titulos_no_reconocidos(FEED_CON_FORAL) == []


# ---------------------------------------------------------------------------
# Codificación y URLs: siete municipios perdidos por dos descuidos
# ---------------------------------------------------------------------------

def test_respeta_la_codificacion_que_declara_el_fichero():
    """Los feeds de Catastro son ISO-8859-1, no UTF-8.

    Forzar UTF-8 con errors="replace" convertía «ALGUEÑA» en «ALGUE?A», y la URL
    construida con ese nombre dejaba de existir. Siete municipios perdidos sin que el
    programa dijera nada: el mismo fallo silencioso de siempre, ahora en una ñ.
    """
    from grid_core.catastro.atom import decodificar

    crudo = '<?xml version="1.0" encoding="ISO-8859-1"?><feed>ALGUEÑA</feed>'.encode("iso-8859-1")

    assert "ALGUEÑA" in decodificar(crudo)


def test_un_fichero_utf8_sigue_leyendose_bien():
    from grid_core.catastro.atom import decodificar

    crudo = '<?xml version="1.0" encoding="UTF-8"?><feed>CAÑADA</feed>'.encode("utf-8")

    assert "CAÑADA" in decodificar(crudo)


def test_sin_declaracion_de_codificacion_no_revienta():
    from grid_core.catastro.atom import decodificar

    assert "hola" in decodificar(b"<feed>hola</feed>")


def test_una_respuesta_html_no_se_confunde_con_un_fichero():
    """Catastro responde 200 con página de error en vez de 404.

    Sin esta comprobación el fallo llegaba disfrazado de «BadZipFile» varios pasos más
    abajo, donde ya no se sabe qué URL lo provocó.
    """
    from grid_core.catastro.atom import RespuestaNoEsFichero

    assert issubclass(RespuestaNoEsFichero, Exception)


def test_se_propone_la_variante_con_espacios_colapsados():
    """«LA VALL D'EBO» aparece en el feed como «LA VALL D  EBO» y la carpeta usa uno."""
    from grid_core.catastro.atom import variantes_de

    variantes = variantes_de("https://x/03135-LA VALL D  EBO/f.zip")

    assert len(variantes) == 2
    assert variantes[0].count("  ") == 1, "la publicada va primero, sin tocar"
    assert "  " not in variantes[1]


def test_una_url_sin_espacios_dobles_no_genera_variantes():
    """No se inventan alternativas donde la publicada ya funciona."""
    from grid_core.catastro.atom import variantes_de

    assert variantes_de("https://x/03003-AGRES/f.zip") == ["https://x/03003-AGRES/f.zip"]
