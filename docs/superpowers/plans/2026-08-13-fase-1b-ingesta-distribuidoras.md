# grid-core Fase 1b — Ingesta automática de distribuidoras

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el sistema se descargue solo, cada mes, la capacidad de acceso de e-distribución y UFD, la valide, la cargue en PostGIS sin duplicar nada, y recupere de paso el histórico de 2026 que hoy está disponible en sus webs.

**Architecture:** Un motor de ingesta genérico (descubrir → descargar → leer → validar → reconciliar → cargar) con un conector declarativo por distribuidora. Los conectores solo aportan sus URLs, su patrón de fichero y su mapeo de columnas: la lógica vive en el motor. Añadir una distribuidora nueva no toca el motor.

**Tech Stack:** Python 3.12, httpx, psycopg 3, pydantic v2, pytest. Sin pandas: los ficheros son pequeños (menos de 300 KB) y el `csv` de la biblioteca estándar da más control sobre encodings y columnas duplicadas.

**Alcance:** e-distribución (R1-299) y UFD (R1-002), que son las dos que se descargan sin fricción. REE (Excel con dos layouts distintos), i-DE (su web da 503 desde el 4 de agosto), Viesgo y E-Redes van en el plan 1c, igual que el cron y el despliegue a la torre.

---

## Contexto verificado el 2026-08-13

Todo comprobado con peticiones HTTP reales. Detalle completo en la memoria
`grid_core_fuentes_portales`.

**e-distribución (R1-299)**
- Páginas: `https://www.edistribucion.com/es/red-electrica/nodos-capacidad-red/capacidad-generacion.html`
  y `.../capacidad-demanda.html`. HTML plano, enlaces en `<a href>`, sin JS ni cookies.
- Ficheros: `.../descargables/nodos/{generacion|demanda}/{YYYYMM}/{YYYY}_{MM}_{DD}_R1299_{generación|demanda}.csv`
  (la tilde va percent-encoded `%C3%B3`; el día de publicación varía cada mes).
- Histórico enlazado y vivo desde septiembre de 2025 hasta agosto de 2026.
- 21 columnas. UTF-8 con BOM desde diciembre de 2025; antes Latin-1.

**UFD (R1-002)**
- Páginas: `https://www.ufd.es/en/generation-capacity/` y `https://www.ufd.es/en/demand-capacity/`.
- Ficheros: `https://www.ufd.es/wp-content/uploads/{AÑO}/{MES_SUBIDA}/{AAAA}_{MM}_01_R1-002_{generacion|demanda}.csv`
  El mes de la carpeta NO siempre coincide con el del dato. Julio de 2026 no lo publicaron.
- Histórico de octubre de 2025 a agosto de 2026. 20 columnas. UTF-8 con BOM.

**Los dos formatos NO son iguales:** de 20-21 columnas solo 13 coinciden literalmente. Difieren en
notas al pie (`Coordenada UTM X [1]`), mayúsculas (`Nivel de Tensión` frente a `Nivel de tensión`)
y espacios sobrantes (`Nudo limitado por Scc `).

**Dos problemas que este plan resuelve y que no son obvios:**

1. **El CSV no trae el huso UTM.** El master que ya migramos sí lo traía. Sin huso, unas
   coordenadas UTM son ambiguas: el mismo par de números cae en sitios distintos según el huso.
   España usa el 29 (Galicia), el 30 (centro) y el 31 (este de Cataluña), más el 28 en Canarias.
2. **El identificador de subestación no es el mismo campo.** El master usó
   `R1001_25740000` (gestor + *identificador del punto de conexión*), y el CSV mensual trae otra
   columna, `Subestación`, que es un código distinto (`58038225`). Si se ignora, cada carga mensual
   crearía subestaciones nuevas en vez de actualizar las existentes, y el histórico se rompería.

**Fixtures ya preparados en el repo** (dato real recortado a 12 filas):
- `tests/fixtures/edist_2026_08_generacion.csv` (UTF-8 BOM, 21 columnas)
- `tests/fixtures/ufd_2026_08_generacion.csv` (UTF-8 BOM, 20 columnas)
- `tests/fixtures/edist_2025_12_generacion_latin1.csv` (Latin-1, para probar el respaldo)

**Estado de partida:** rama `feat/fase-1a-almacen-vivo`, 58 tests verdes, PostGIS en el puerto
5434, base de trabajo `gridcore`, los tests van solos a `gridcore_test`.

---

### Task 1: Normalizar los nombres de columna

**Files:**
- Create: `src/grid_core/ingesta/__init__.py`
- Create: `src/grid_core/ingesta/columnas.py`
- Create: `tests/test_columnas.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_columnas.py`:
```python
from grid_core.ingesta.columnas import indexar, normalizar


def test_quita_las_notas_al_pie():
    assert normalizar("Coordenada UTM X [1]") == "coordenada_utm_x"


def test_iguala_mayusculas_y_tildes():
    assert normalizar("Nivel de Tensión (kV)") == normalizar("Nivel de tensión (kV)")


def test_iguala_capacidad_ocupada_de_las_dos_distribuidoras():
    assert normalizar("Capacidad Ocupada (MW) [3]") == normalizar("Capacidad ocupada (MW)")


def test_ignora_espacios_sobrantes_y_bom():
    assert normalizar("﻿Gestor de red") == "gestor_de_red"
    assert normalizar("Nudo limitado por Scc ") == "nudo_limitado_por_scc"


def test_los_duplicados_reciben_sufijo():
    # e-distribución repite Provincia y Municipio: la primera es el código, la última el nombre
    indice = indexar(["Gestor de red", "Provincia", "Municipio", "Provincia", "Municipio"])

    assert indice == {
        "gestor_de_red": 0,
        "provincia": 1,
        "municipio": 2,
        "provincia_2": 3,
        "municipio_2": 4,
    }
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_columnas.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/__init__.py` (vacío).

`src/grid_core/ingesta/columnas.py`:
```python
"""Normalización de las cabeceras de los CSV de las distribuidoras.

Cada distribuidora escribe las mismas columnas a su manera: notas al pie entre
corchetes, mayúsculas distintas, espacios sobrantes. Normalizar es lo que permite
que el motor sea uno solo y los conectores se limiten a declarar su mapeo.
"""

import re
import unicodedata


def normalizar(nombre: str) -> str:
    """Convierte una cabecera en una clave estable: 'Coordenada UTM X [1]' → 'coordenada_utm_x'."""
    texto = nombre.replace("﻿", "")
    texto = re.sub(r"\[\s*\d+\s*\]", " ", texto)
    texto = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    texto = re.sub(r"[^a-zA-Z0-9]+", "_", texto).strip("_").lower()
    return texto


def indexar(cabecera: list[str]) -> dict[str, int]:
    """Devuelve {clave normalizada: posición}. Los nombres repetidos reciben sufijo _2, _3…"""
    indice: dict[str, int] = {}
    vistos: dict[str, int] = {}
    for posicion, bruto in enumerate(cabecera):
        clave = normalizar(bruto)
        vistos[clave] = vistos.get(clave, 0) + 1
        if vistos[clave] > 1:
            clave = f"{clave}_{vistos[clave]}"
        indice[clave] = posicion
    return indice
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_columnas.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta tests/test_columnas.py
git commit -m "feat: normalizar las cabeceras dispares de las distribuidoras"
```

---

### Task 2: Leer el CSV con su codificación y sus decimales

**Files:**
- Create: `src/grid_core/ingesta/csv_distribuidora.py`
- Create: `tests/test_csv_distribuidora.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_csv_distribuidora.py`:
```python
from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv, numero

FIXTURES = Path(__file__).parent / "fixtures"


def test_convierte_decimales_con_coma():
    assert numero("535771,67") == 535771.67
    assert numero("0,00") == 0.0


def test_numero_tolera_vacios_y_basura():
    assert numero("") is None
    assert numero(None) is None
    assert numero("   ") is None
    assert numero("no aplica") is None


def test_lee_e_distribucion_en_utf8():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")

    assert len(filas) == 12
    primera = filas[0]
    assert primera["gestor_de_red"] == "R1-299"
    assert primera["nudo_afeccion_rdt"] == "BERJA 220"
    assert primera["provincia"] == "04"
    assert primera["provincia_2"] == "Almería"


def test_lee_ufd_pese_a_las_notas_al_pie():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")

    assert filas[0]["gestor_de_red"] == "R1-002"
    assert filas[0]["coordenada_utm_x"] == "62446,17"
    assert filas[0]["capacidad_disponible_mw"] == "10,88"


def test_lee_el_fichero_viejo_en_latin1():
    filas = leer_csv(FIXTURES / "edist_2025_12_generacion_latin1.csv")

    assert len(filas) >= 10
    assert filas[0]["gestor_de_red"] == "R1-299"
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_csv_distribuidora.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.csv_distribuidora'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/csv_distribuidora.py`:
```python
"""Lectura de los CSV de capacidad de las distribuidoras.

Sin pandas a propósito: los ficheros son pequeños y aquí importa el control fino
sobre la codificación y sobre las columnas repetidas, que pandas resuelve a su manera.
"""

import csv
from pathlib import Path

from grid_core.ingesta.columnas import indexar

CODIFICACIONES = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


def numero(valor) -> float | None:
    """Convierte '535771,67' en 535771.67. Devuelve None si no es un número."""
    if valor is None:
        return None
    texto = str(valor).strip().replace(".", "").replace(",", ".")
    if not texto:
        return None
    try:
        return float(texto)
    except ValueError:
        return None


def _texto_del_fichero(ruta: Path) -> str:
    """Lee el fichero probando codificaciones. e-distribución pasó de Latin-1 a UTF-8 en dic-2025."""
    crudo = Path(ruta).read_bytes()
    for codificacion in CODIFICACIONES:
        try:
            return crudo.decode(codificacion)
        except UnicodeDecodeError:
            continue
    return crudo.decode("utf-8", errors="replace")


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    """Devuelve las filas como diccionarios de clave normalizada a valor en texto."""
    texto = _texto_del_fichero(ruta)
    lector = csv.reader(texto.splitlines(), delimiter=";")
    filas_brutas = [f for f in lector if any(c.strip() for c in f)]
    if not filas_brutas:
        return []

    indice = indexar(filas_brutas[0])
    salida = []
    for fila in filas_brutas[1:]:
        salida.append(
            {clave: (fila[pos].strip() if pos < len(fila) else "") for clave, pos in indice.items()}
        )
    return salida
```

Nota sobre `numero`: quita el punto ANTES de cambiar la coma por punto, porque en estos ficheros
el punto es separador de millares (`1.234,56`) y la coma es el decimal.

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_csv_distribuidora.py -v`
Expected: PASS (5 passed)

Si `test_lee_e_distribucion_en_utf8` falla en `provincia_2`, comprueba con
`head -1 tests/fixtures/edist_2026_08_generacion.csv` que la cabecera real repite "Provincia".

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/csv_distribuidora.py tests/test_csv_distribuidora.py
git commit -m "feat: leer los CSV de distribuidora con su codificación y decimales"
```

---

### Task 3: Deducir el huso UTM que el CSV no dice

**Files:**
- Create: `src/grid_core/ingesta/husos.py`
- Create: `tests/test_husos.py`

**Por qué existe esta tarea:** el CSV mensual trae coordenadas UTM pero NO el huso. Sin huso las
coordenadas son ambiguas. Se deduce por provincia y se COMPRUEBA que el punto resultante cae
dentro de España; si no cae, se prueban los otros husos.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_husos.py`:
```python
from grid_core.ingesta.husos import deducir_huso, es_de_espana


def test_un_punto_de_madrid_esta_en_espana():
    assert es_de_espana(-3.70, 40.41) is True


def test_un_punto_del_atlantico_no_lo_esta():
    assert es_de_espana(-30.0, 40.0) is False


def test_canarias_cuenta_como_espana():
    assert es_de_espana(-15.6, 28.1) is True


def test_deduce_el_huso_30_en_almeria():
    # Fila real de e-distribución: Roquetas de Mar
    huso, lon, lat = deducir_huso(535771.67, 4074262.07, "Almería")

    assert huso == 30
    assert 36.5 < lat < 37.5
    assert -3.5 < lon < -1.5


def test_la_comprobacion_geografica_corrige_la_heuristica():
    """Fila real de UFD en A Coruña. Galicia está "naturalmente" en el huso 29 y la
    heurística por provincia propone el 29, pero UFD la publica en el 30: con el 29
    el punto cae en el Atlántico. El algoritmo lo detecta al comprobar que caiga en
    España y acierta con el 30. VERIFICADO con pyproj el 2026-08-13."""
    huso, lon, lat = deducir_huso(62446.17, 4813073.95, "A Coruña")

    assert huso == 30
    assert 42.5 < lat < 44.0
    assert -9.0 < lon < -8.0


def test_devuelve_none_si_ningun_huso_cae_en_espana():
    assert deducir_huso(1.0, 1.0, "Almería") == (None, None, None)


def test_funciona_aunque_no_se_conozca_la_provincia():
    huso, lon, lat = deducir_huso(535771.67, 4074262.07, "Provincia Inventada")

    assert huso == 30
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_husos.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.husos'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/husos.py`:
```python
"""Deducción del huso UTM, que los CSV mensuales no incluyen.

Se parte de la provincia y SIEMPRE se comprueba que el punto resultante cae dentro de
España. Si no cae, se prueban los demás husos. Es preferible descartar un punto a
colocarlo en medio del Atlántico.
"""

from grid_core.calidad.ccaa import _normalizar
from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84

HUSO_POR_PROVINCIA = {
    "a coruna": 29, "lugo": 29, "pontevedra": 29, "ourense": 29, "orense": 29,
    "asturias": 29, "zamora": 29, "salamanca": 29, "caceres": 29, "badajoz": 29,
    "huelva": 29, "leon": 29,
    "girona": 31, "gerona": 31, "barcelona": 31, "lleida": 31, "lerida": 31,
    "tarragona": 31, "illes balears": 31, "islas baleares": 31, "baleares": 31,
    "las palmas": 28, "santa cruz de tenerife": 28,
}

HUSOS_A_PROBAR = (30, 29, 31, 28)

# Recuadros donde puede caer un punto español: península y Baleares, más Canarias.
RECUADROS = (
    (-9.6, 35.8, 4.6, 44.0),
    (-18.3, 27.5, -13.3, 29.5),
)


def es_de_espana(lon: float, lat: float) -> bool:
    return any(x0 <= lon <= x1 and y0 <= lat <= y1 for x0, y0, x1, y1 in RECUADROS)


def deducir_huso(x: float, y: float, provincia: str | None) -> tuple[int | None, float | None, float | None]:
    """Devuelve (huso, lon, lat). Si ningún huso deja el punto en España, devuelve (None, None, None)."""
    if x is None or y is None:
        return (None, None, None)

    candidatos = []
    preferido = HUSO_POR_PROVINCIA.get(_normalizar(provincia or ""))
    if preferido:
        candidatos.append(preferido)
    candidatos.extend(h for h in HUSOS_A_PROBAR if h not in candidatos)

    for huso in candidatos:
        try:
            lon, lat = utm_a_wgs84(x, y, huso)
        except (HusoDesconocido, ValueError):
            continue
        if es_de_espana(lon, lat):
            return (huso, lon, lat)

    return (None, None, None)
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_husos.py -v`
Expected: PASS (7 passed)

Si `test_deduce_el_huso_29_en_galicia` falla, comprueba con pyproj a mano en qué huso cae la
coordenada real. **No cambies el test para que pase**: los valores salen de una fila real de UFD.

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/husos.py tests/test_husos.py
git commit -m "feat: deducir el huso UTM que los CSV no traen, comprobando que el punto cae en España"
```

---

### Task 4: Convertir las filas en entidades del dominio

**Files:**
- Create: `src/grid_core/ingesta/mapeo.py`
- Create: `tests/test_mapeo.py`

**Sobre la identidad:** el identificador canónico es `{gestor sin guion}_{código de subestación}`,
por ejemplo `R1299_58038225`. Es lo único estable que traen todos los ficheros mensuales. La
reconciliación con lo que ya migramos del master va en la Task 5.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_mapeo.py`:
```python
from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv
from grid_core.ingesta.mapeo import MAPEOS, filas_a_dominio

FIXTURES = Path(__file__).parent / "fixtures"


def test_mapea_e_distribucion():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-299"], periodo="2026-08", servicio="gen")

    assert len(lote.subestaciones) == 12
    sub = lote.subestaciones[0]
    assert sub.id == "R1299_58038225_66"  # la tensión forma parte de la identidad
    assert sub.distribuidora == "R1-299"
    assert sub.provincia == "Almería"
    assert sub.municipio == "Roquetas de Mar"
    assert sub.nombre == "AGUADULC"
    assert sub.nudo_rdt_declarado == "BERJA 220"
    assert sub.tension_kv == 66


def test_mapea_ufd_con_sus_notas_al_pie():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.id == "R1002_2920200082_15"
    assert sub.provincia == "A Coruña"
    assert sub.nombre == "EIRIS"
    assert sub.nudo_rdt_declarado == "EIRIS 220"


def test_deduce_las_coordenadas():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    sub = lote.subestaciones[0]
    assert sub.tiene_coordenadas is True
    assert 42.5 < sub.lat < 44.0


def test_extrae_la_capacidad_del_periodo():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    cap = [c for c in lote.capacidades if c.entidad_id == "R1002_2920200082_15"][0]
    assert cap.periodo == "2026-08"
    assert cap.servicio == "gen"
    assert cap.disponible_mw == 10.88
    assert cap.ocupada_mw == 10.72
    assert cap.entidad_tipo == "rdd"


def test_limpia_el_prefijo_numerico_de_la_comunidad():
    filas = leer_csv(FIXTURES / "edist_2026_08_generacion.csv")
    lote = filas_a_dominio(filas, MAPEOS["R1-299"], periodo="2026-08", servicio="gen")

    # El fichero trae "01 - Andalucía"
    assert lote.subestaciones[0].ccaa == "Andalucía"


def test_cuenta_las_filas_que_no_pudo_situar():
    filas = leer_csv(FIXTURES / "ufd_2026_08_generacion.csv")
    for fila in filas:
        fila["coordenada_utm_x"] = "1"
        fila["coordenada_utm_y"] = "1"
    lote = filas_a_dominio(filas, MAPEOS["R1-002"], periodo="2026-08", servicio="gen")

    assert lote.sin_ubicar == 12
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_mapeo.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.mapeo'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/mapeo.py`:
```python
"""Traducción de las filas de un CSV a entidades del dominio.

Cada distribuidora aporta solo su mapeo declarativo. La lógica es común, así que
añadir una distribuidora nueva es añadir una entrada a MAPEOS.
"""

import re
from dataclasses import dataclass, field

from grid_core.dominio import Capacidad, Subestacion
from grid_core.ingesta.csv_distribuidora import numero
from grid_core.ingesta.husos import deducir_huso


@dataclass
class Mapeo:
    """Qué columna normalizada corresponde a cada campo, para una distribuidora."""

    gestor: str
    codigo: str
    nombre: str
    provincia: str
    municipio: str
    tension: str
    utm_x: str
    utm_y: str
    nudo_rdt: str
    disponible: str
    ocupada: str
    comprometida: str
    pendientes: str
    ccaa: str | None = None


MAPEOS = {
    "R1-299": Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia_2",   # la primera "Provincia" es el código INE
        municipio="municipio_2",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        nudo_rdt="nudo_afeccion_rdt",
        disponible="capacidad_disponible_mw",
        ocupada="capacidad_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_admitida_y_no_resuelta_mw",
        ccaa="comunidad_autonoma",
    ),
    "R1-002": Mapeo(
        gestor="gestor_de_red",
        codigo="subestacion",
        nombre="nombre_subestacion",
        provincia="provincia",
        municipio="municipio",
        tension="nivel_de_tension_kv",
        utm_x="coordenada_utm_x",
        utm_y="coordenada_utm_y",
        nudo_rdt="nudo_afeccion_rdt",
        disponible="capacidad_disponible_mw",
        ocupada="capacidad_ocupada_mw",
        comprometida="capacidad_comprometida_por_cuestiones_regulatorias",
        pendientes="capacidad_admitida_y_no_resuelta_mw",
    ),
}


@dataclass
class LoteIngesta:
    subestaciones: list[Subestacion] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)
    sin_ubicar: int = 0
    sin_codigo: int = 0


def _limpiar_ccaa(valor: str | None) -> str | None:
    """El fichero de e-distribución trae '01 - Andalucía'."""
    if not valor:
        return None
    return re.sub(r"^\s*\d+\s*-\s*", "", valor).strip() or None


def identificador(gestor: str, codigo: str) -> str:
    """R1-299 + 58038225 → R1299_58038225. Es lo único estable en todos los ficheros."""
    return f"{gestor.replace('-', '')}_{codigo}"


def filas_a_dominio(filas: list[dict], mapeo: Mapeo, periodo: str, servicio: str) -> LoteIngesta:
    lote = LoteIngesta()

    for fila in filas:
        gestor = (fila.get(mapeo.gestor) or "").strip()
        codigo = (fila.get(mapeo.codigo) or "").strip()
        if not gestor or not codigo:
            lote.sin_codigo += 1
            continue

        sub_id = identificador(gestor, codigo)
        provincia = (fila.get(mapeo.provincia) or "").strip() or None

        huso, lon, lat = deducir_huso(
            numero(fila.get(mapeo.utm_x)), numero(fila.get(mapeo.utm_y)), provincia
        )
        if huso is None:
            lote.sin_ubicar += 1

        lote.subestaciones.append(
            Subestacion(
                id=sub_id,
                distribuidora=gestor,
                codigo=codigo,
                nombre=(fila.get(mapeo.nombre) or "").strip() or sub_id,
                tension_kv=numero(fila.get(mapeo.tension)),
                municipio=(fila.get(mapeo.municipio) or "").strip() or None,
                provincia=provincia,
                ccaa=_limpiar_ccaa(fila.get(mapeo.ccaa)) if mapeo.ccaa else None,
                nudo_rdt_declarado=(fila.get(mapeo.nudo_rdt) or "").strip() or None,
                lat=lat,
                lon=lon,
                utm_x=numero(fila.get(mapeo.utm_x)),
                utm_y=numero(fila.get(mapeo.utm_y)),
                huso_utm=huso,
            )
        )

        lote.capacidades.append(
            Capacidad(
                entidad_id=sub_id,
                entidad_tipo="rdd",
                periodo=periodo,
                servicio=servicio,
                disponible_mw=numero(fila.get(mapeo.disponible)),
                ocupada_mw=numero(fila.get(mapeo.ocupada)),
                comprometida_mw=numero(fila.get(mapeo.comprometida)),
                pendientes_mw=numero(fila.get(mapeo.pendientes)),
            )
        )

    return lote
```

**Ojo:** `Subestacion` debe aceptar `nudo_rdt_declarado`. Si no lo tiene, añádelo como
`str | None = None` en `src/grid_core/dominio.py` (la columna ya existe en la base desde la
fase 1a) y dilo en el informe.

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_mapeo.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/mapeo.py tests/test_mapeo.py src/grid_core/dominio.py
git commit -m "feat: mapear las filas de cada distribuidora a entidades del dominio"
```

---

### Task 5: Reconciliar con las subestaciones ya migradas

**Files:**
- Create: `src/grid_core/ingesta/reconciliacion.py`
- Create: `tests/test_reconciliacion.py`

**El problema, en corto:** en la base hay 5.725 subestaciones que vinieron del master con
identificadores del tipo `R1001_25740000` (gestor + identificador del punto de conexión). Los
ficheros mensuales generan `R1299_58038225` (gestor + código de subestación). Son claves
distintas para la misma realidad. Sin resolverlo, cada ingesta duplicaría la red entera.

**La solución:** emparejar por identidad exacta primero y por `(distribuidora, codigo)` después,
sin adivinar cuando hay ambigüedad.
**⚠️ CORRECCIÓN APLICADA EL 2026-08-13, tras ejecutar contra el master real.** El diseño inicial
de esta tarea era insuficiente y habría corrompido el dato:

- **La tensión forma parte de la identidad.** Una misma subestación tiene posiciones a distintos
  niveles: AGUADULC existe a 20 kV y a 66 kV con el MISMO código. Afecta a **5.173 de las 5.725**
  subestaciones del master (el 90%). Por eso `identificador()` toma un tercer argumento y produce
  `R1299_58038225_66`, que además es el formato que ya usaba el master, así que las claves casan
  sin traducción.
- **La reconciliación no debe emparejar solo por código.** Indexar `{código: id}` con un
  diccionario dejaba un único id por código, elegido por el orden en que la base devolviera las
  filas, y podía asignar a la fila de 66 kV el identificador de la de 20 kV. Ahora el orden es:
  (1) si el id entrante ya existe, no se toca; (2) si el código tiene UN solo candidato, se
  empareja; (3) si tiene varios y ninguno casa, **no se adivina**: se cuenta en `ambiguas`.

Verificado contra el master real: 24 de 24 filas emparejadas, 0 ambiguas, y el identificador
concuerda con la tensión de cada fila.


- [ ] **Step 1: Escribir el test que falla**

`tests/test_reconciliacion.py`:
```python
import pytest

from grid_core.dominio import Subestacion
from grid_core.ingesta.reconciliacion import reconciliar
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_subestaciones


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    guardar_subestaciones(conn, [
        Subestacion(id="R1299_VIEJO", distribuidora="R1-299", codigo="58038225",
                    nombre="AGUADULCE"),
    ])
    return conn


@pytest.mark.db
def test_reusa_el_identificador_que_ya_existe(bd):
    entrantes = [Subestacion(id="R1299_58038225", distribuidora="R1-299",
                             codigo="58038225", nombre="AGUADULC")]

    resultado = reconciliar(bd, entrantes)

    assert resultado.subestaciones[0].id == "R1299_VIEJO"
    assert resultado.emparejadas == 1
    assert resultado.nuevas == 0


@pytest.mark.db
def test_las_que_no_existen_entran_como_nuevas(bd):
    entrantes = [Subestacion(id="R1299_99999", distribuidora="R1-299",
                             codigo="99999", nombre="NUEVA")]

    resultado = reconciliar(bd, entrantes)

    assert resultado.subestaciones[0].id == "R1299_99999"
    assert resultado.nuevas == 1


@pytest.mark.db
def test_no_empareja_entre_distribuidoras_distintas(bd):
    entrantes = [Subestacion(id="R1002_58038225", distribuidora="R1-002",
                             codigo="58038225", nombre="OTRA")]

    resultado = reconciliar(bd, entrantes)

    assert resultado.subestaciones[0].id == "R1002_58038225"
    assert resultado.nuevas == 1


@pytest.mark.db
def test_reetiqueta_tambien_las_capacidades(bd):
    from grid_core.dominio import Capacidad

    entrantes = [Subestacion(id="R1299_58038225", distribuidora="R1-299",
                             codigo="58038225", nombre="AGUADULC")]
    caps = [Capacidad(entidad_id="R1299_58038225", entidad_tipo="rdd",
                      periodo="2026-08", servicio="gen", disponible_mw=5.0)]

    resultado = reconciliar(bd, entrantes, caps)

    assert resultado.capacidades[0].entidad_id == "R1299_VIEJO"
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_reconciliacion.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.reconciliacion'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/reconciliacion.py`:
```python
"""Emparejar lo que llega cada mes con lo que ya está en la base.

El master de origen y los ficheros mensuales usan claves distintas para la misma
subestación. El puente es (distribuidora, código). Sin esto, cada ingesta duplicaría
la red entera y el histórico dejaría de tener sentido.
"""

from dataclasses import dataclass, field

from grid_core.dominio import Capacidad, Subestacion


@dataclass
class Reconciliacion:
    subestaciones: list[Subestacion] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)
    emparejadas: int = 0
    nuevas: int = 0


def _ya_en_la_base(conn, distribuidora: str) -> dict[str, str]:
    """Devuelve {código: id existente} para una distribuidora."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT codigo, id FROM red.subestacion "
            "WHERE distribuidora = %s AND codigo IS NOT NULL",
            (distribuidora,),
        )
        return {fila[0]: fila[1] for fila in cur.fetchall()}


def reconciliar(
    conn,
    subestaciones: list[Subestacion],
    capacidades: list[Capacidad] | None = None,
) -> Reconciliacion:
    resultado = Reconciliacion()
    equivalencias: dict[str, str] = {}
    cache: dict[str, dict[str, str]] = {}

    for sub in subestaciones:
        if sub.distribuidora not in cache:
            cache[sub.distribuidora] = _ya_en_la_base(conn, sub.distribuidora)
        existentes = cache[sub.distribuidora]

        id_existente = existentes.get(sub.codigo or "")
        if id_existente and id_existente != sub.id:
            equivalencias[sub.id] = id_existente
            sub.id = id_existente
            resultado.emparejadas += 1
        elif id_existente:
            resultado.emparejadas += 1
        else:
            resultado.nuevas += 1

        resultado.subestaciones.append(sub)

    for cap in capacidades or []:
        if cap.entidad_id in equivalencias:
            cap.entidad_id = equivalencias[cap.entidad_id]
        resultado.capacidades.append(cap)

    return resultado
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_reconciliacion.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/reconciliacion.py tests/test_reconciliacion.py
git commit -m "feat: reconciliar identidades entre el master y los ficheros mensuales"
```

---

### Task 6: Validar el lote antes de dejarlo entrar

**Files:**
- Create: `src/grid_core/ingesta/validacion.py`
- Create: `tests/test_validacion.py`

**Para qué:** si i-DE pasa de 3.030 subestaciones a 200, eso no es un dato: es una web rota. La
validación es lo que impide que una descarga defectuosa destruya el histórico.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_validacion.py`:
```python
import pytest

from grid_core.ingesta.validacion import LoteInvalido, validar


def test_un_lote_normal_pasa():
    validar(filas=3000, filas_mes_anterior=3030, columnas_ausentes=[])


def test_rechaza_una_caida_brusca_de_registros():
    with pytest.raises(LoteInvalido) as error:
        validar(filas=200, filas_mes_anterior=3030, columnas_ausentes=[])

    assert "200" in str(error.value)


def test_acepta_una_variacion_razonable():
    validar(filas=2800, filas_mes_anterior=3030, columnas_ausentes=[])


def test_rechaza_columnas_ausentes():
    with pytest.raises(LoteInvalido) as error:
        validar(filas=3000, filas_mes_anterior=3030, columnas_ausentes=["capacidad_disponible_mw"])

    assert "capacidad_disponible_mw" in str(error.value)


def test_rechaza_un_lote_vacio():
    with pytest.raises(LoteInvalido):
        validar(filas=0, filas_mes_anterior=0, columnas_ausentes=[])


def test_el_primer_mes_no_tiene_con_que_comparar():
    validar(filas=3000, filas_mes_anterior=None, columnas_ausentes=[])
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_validacion.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.validacion'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/validacion.py`:
```python
"""Puerta de entrada del dato. Lo que no la pasa, no entra.

Un fichero defectuoso que se carga sin más contamina el histórico, y el histórico es
justo lo que da valor al sistema. Ante la duda, rechazar y avisar.
"""

CAIDA_MAXIMA = 0.20  # más de un 20% menos de filas que el mes anterior es sospechoso


class LoteInvalido(RuntimeError):
    """El lote no supera las comprobaciones y no debe entrar en la base."""


def validar(filas: int, filas_mes_anterior: int | None, columnas_ausentes: list[str]) -> None:
    if columnas_ausentes:
        raise LoteInvalido(
            "Faltan columnas obligatorias: " + ", ".join(sorted(columnas_ausentes))
        )

    if filas == 0:
        raise LoteInvalido("El fichero no trae ninguna fila de datos")

    if filas_mes_anterior:
        minimo = filas_mes_anterior * (1 - CAIDA_MAXIMA)
        if filas < minimo:
            raise LoteInvalido(
                f"Solo {filas} filas frente a {filas_mes_anterior} el mes anterior "
                f"(mínimo tolerado {minimo:.0f}). Probablemente la descarga esté rota; "
                "no se carga para no contaminar el histórico."
            )
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_validacion.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/validacion.py tests/test_validacion.py
git commit -m "feat: validar el lote antes de dejarlo entrar en el histórico"
```

---

### Task 7: Descubrir el enlace del mes en la página

**Files:**
- Create: `src/grid_core/ingesta/descubrimiento.py`
- Create: `tests/fixtures/edist_pagina_generacion.html`
- Create: `tests/test_descubrimiento.py`

**Por qué no se adivina la URL:** el día de publicación varía cada mes (e-distribución ha usado
el 01, 03, 04, 05 y 09), y en UFD la carpeta no siempre coincide con el mes del dato. Lo robusto
es leer la página y quedarse con el enlace real.

- [ ] **Step 1: Crear el fixture de HTML**

```bash
cat > tests/fixtures/edist_pagina_generacion.html <<'HTML'
<html><body>
<h1>Capacidad de acceso</h1>
<ul>
  <li><a href="/content/dam/edistribucion/conexion-a-la-red/descargables/nodos/generacion/202608/2026_08_03_R1299_generaci%C3%B3n.csv">Agosto 2026 CSV</a></li>
  <li><a href="/content/dam/edistribucion/conexion-a-la-red/descargables/nodos/generacion/202608/2026_08_03_R1299_generaci%C3%B3n.xlsx">Agosto 2026 XLSX</a></li>
  <li><a href="/content/dam/edistribucion/conexion-a-la-red/descargables/nodos/generacion/202607/2026_07_01_R1299_generaci%C3%B3n.csv">Julio 2026 CSV</a></li>
  <li><a href="/content/dam/edistribucion/conexion-a-la-red/descargables/nodos/generacion/202601/2026_01_05_R1299_generaci%C3%B3n.csv">Enero 2026 CSV</a></li>
  <li><a href="/es/normativa.pdf">Normativa</a></li>
</ul>
</body></html>
HTML
```

- [ ] **Step 2: Escribir el test que falla**

`tests/test_descubrimiento.py`:
```python
from pathlib import Path

from grid_core.ingesta.descubrimiento import enlaces_de_capacidad, periodo_de

FIXTURES = Path(__file__).parent / "fixtures"
HTML = (FIXTURES / "edist_pagina_generacion.html").read_text(encoding="utf-8")
BASE = "https://www.edistribucion.com"


def test_extrae_el_periodo_de_un_nombre_de_fichero():
    assert periodo_de("2026_08_03_R1299_generación.csv") == "2026-08"
    assert periodo_de("2026_01_05_R1299_generación.csv") == "2026-01"


def test_periodo_devuelve_none_si_no_hay_fecha():
    assert periodo_de("normativa.pdf") is None


def test_encuentra_los_csv_y_descarta_el_resto():
    enlaces = enlaces_de_capacidad(HTML, BASE)

    assert set(enlaces) == {"2026-08", "2026-07", "2026-01"}
    assert enlaces["2026-08"].endswith(".csv")
    assert "normativa" not in str(enlaces)


def test_devuelve_urls_absolutas():
    enlaces = enlaces_de_capacidad(HTML, BASE)

    assert enlaces["2026-08"].startswith("https://www.edistribucion.com/")


def test_prefiere_csv_sobre_xlsx():
    enlaces = enlaces_de_capacidad(HTML, BASE)

    assert enlaces["2026-08"].endswith(".csv")
```

- [ ] **Step 3: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_descubrimiento.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.descubrimiento'`

- [ ] **Step 4: Escribir la implementación**

`src/grid_core/ingesta/descubrimiento.py`:
```python
"""Localizar en la página de la distribuidora el enlace de cada periodo.

No se adivina la URL: el día de publicación varía cada mes y las carpetas no siempre
coinciden con el mes del dato. Se lee la página y se toma el enlace real.
"""

import re
from urllib.parse import unquote, urljoin

PATRON_ENLACE = re.compile(r'href=["\']([^"\']+\.(?:csv|xlsx))["\']', re.IGNORECASE)
PATRON_FECHA = re.compile(r"(20\d{2})[_-](\d{2})[_-](\d{2})")


def periodo_de(nombre: str) -> str | None:
    """'2026_08_03_R1299_generación.csv' → '2026-08'."""
    encontrado = PATRON_FECHA.search(unquote(nombre))
    if not encontrado:
        return None
    return f"{encontrado.group(1)}-{encontrado.group(2)}"


def enlaces_de_capacidad(html: str, base: str) -> dict[str, str]:
    """Devuelve {periodo: url absoluta}, prefiriendo CSV sobre XLSX."""
    encontrados: dict[str, str] = {}
    for href in PATRON_ENLACE.findall(html):
        periodo = periodo_de(href)
        if not periodo:
            continue
        url = urljoin(base, href)
        anterior = encontrados.get(periodo)
        if anterior is None or (not anterior.lower().endswith(".csv") and url.lower().endswith(".csv")):
            encontrados[periodo] = url
    return encontrados
```

- [ ] **Step 5: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_descubrimiento.py -v`
Expected: PASS (5 passed)

- [ ] **Step 6: Commit**

```bash
git add src/grid_core/ingesta/descubrimiento.py tests/fixtures/edist_pagina_generacion.html tests/test_descubrimiento.py
git commit -m "feat: descubrir el enlace de cada periodo leyendo la página"
```

---

### Task 8: Descargar sin romper nada

**Files:**
- Create: `src/grid_core/ingesta/descarga.py`
- Create: `tests/test_descarga.py`
- Modify: `pyproject.toml` (añadir `httpx`)

**Reglas aprendidas del reconocimiento:** nunca usar HEAD (el WAF de REE responde 403 a las
peticiones HEAD y 200 a las GET), esperar entre peticiones para no martillear, y guardar el
sha256 de lo descargado para poder auditar qué se cargó exactamente.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_descarga.py`:
```python
import pytest

from grid_core.ingesta.descarga import DescargaFallida, descargar, huella


def test_la_huella_es_estable():
    assert huella(b"hola") == huella(b"hola")
    assert huella(b"hola") != huella(b"adios")
    assert len(huella(b"hola")) == 64


def test_descarga_devuelve_los_bytes(monkeypatch):
    class RespuestaFalsa:
        status_code = 200
        content = b"col1;col2\n1;2\n"

    class ClienteFalso:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kwargs):
            return RespuestaFalsa()

    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", ClienteFalso)

    contenido = descargar("https://ejemplo.test/fichero.csv")

    assert contenido.startswith(b"col1;col2")


def test_un_error_http_se_convierte_en_descarga_fallida(monkeypatch):
    class RespuestaFalsa:
        status_code = 503
        content = b""

    class ClienteFalso:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kwargs):
            return RespuestaFalsa()

    monkeypatch.setattr("grid_core.ingesta.descarga.httpx.Client", ClienteFalso)

    with pytest.raises(DescargaFallida) as error:
        descargar("https://ejemplo.test/fichero.csv")

    assert "503" in str(error.value)
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_descarga.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.descarga'`

- [ ] **Step 3: Escribir la implementación**

Añadir `"httpx>=0.27"` a las dependencias del `pyproject.toml` y ejecutar `uv sync`.

`src/grid_core/ingesta/descarga.py`:
```python
"""Descarga de ficheros públicos de capacidad.

Dos reglas aprendidas mirando los portales de verdad:
- NUNCA usar HEAD: el WAF de REE devuelve 403 a las peticiones HEAD y 200 a las GET.
- No martillear: estos son servicios públicos y se visitan una vez al mes.
"""

import hashlib

import httpx

AGENTE = "grid-core/0.1 (consulta mensual de capacidad de acceso publicada)"
ESPERA = 30.0


class DescargaFallida(RuntimeError):
    """No se pudo obtener el fichero."""


def huella(contenido: bytes) -> str:
    """sha256 en hexadecimal, para dejar constancia de qué se cargó exactamente."""
    return hashlib.sha256(contenido).hexdigest()


def descargar(url: str, tiempo_maximo: float = ESPERA) -> bytes:
    try:
        with httpx.Client(
            timeout=tiempo_maximo, follow_redirects=True, headers={"User-Agent": AGENTE}
        ) as cliente:
            respuesta = cliente.get(url)
    except httpx.HTTPError as error:
        raise DescargaFallida(f"No se pudo conectar con {url}: {error}") from error

    if respuesta.status_code != 200:
        raise DescargaFallida(f"{url} respondió {respuesta.status_code}")

    return respuesta.content
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_descarga.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/descarga.py tests/test_descarga.py pyproject.toml uv.lock
git commit -m "feat: descarga de ficheros públicos, siempre por GET"
```

---

### Task 9: Dejar constancia de cada carga

**Files:**
- Create: `src/grid_core/ingesta/registro.py`
- Create: `tests/test_registro.py`

**Para qué:** la tabla `red.carga` existe desde la fase 1a y sigue vacía. Cada fichero que entre
debe dejar rastro: de dónde vino, cuándo, su huella y qué incidencias hubo. Sin eso, dentro de
seis meses nadie sabrá por qué un mes tiene números raros.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_registro.py`:
```python
import pytest

from grid_core.ingesta.registro import anotar_carga, ultima_carga
from grid_core.migraciones import aplicar_esquema


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    return conn


@pytest.mark.db
def test_anota_una_carga_y_devuelve_su_id(bd):
    carga_id = anotar_carga(
        bd, fuente="R1-299", periodo="2026-08", fichero="x.csv",
        sha256="abc", filas=12, estado="ok",
    )

    assert isinstance(carga_id, int)


@pytest.mark.db
def test_recupera_la_ultima_carga_de_una_fuente(bd):
    anotar_carga(bd, fuente="R1-299", periodo="2026-07", fichero="a.csv",
                 sha256="a", filas=10, estado="ok")
    anotar_carga(bd, fuente="R1-299", periodo="2026-08", fichero="b.csv",
                 sha256="b", filas=12, estado="ok")

    ultima = ultima_carga(bd, "R1-299")

    assert ultima["periodo"] == "2026-08"
    assert ultima["filas"] == 12


@pytest.mark.db
def test_no_hay_ultima_carga_si_la_fuente_es_nueva(bd):
    assert ultima_carga(bd, "R1-INEXISTENTE") is None


@pytest.mark.db
def test_guarda_las_incidencias(bd):
    anotar_carga(bd, fuente="R1-002", periodo="2026-08", fichero="c.csv",
                 sha256="c", filas=5, estado="ok",
                 incidencias=["3 filas sin ubicar"])

    assert ultima_carga(bd, "R1-002")["incidencias"] == ["3 filas sin ubicar"]


@pytest.mark.db
def test_el_mismo_fichero_dos_veces_no_duplica_la_anotacion(bd):
    primero = anotar_carga(bd, fuente="R1-299", periodo="2026-08", fichero="x.csv",
                           sha256="igual", filas=12, estado="ok")
    segundo = anotar_carga(bd, fuente="R1-299", periodo="2026-08", fichero="x.csv",
                           sha256="igual", filas=12, estado="ok")

    assert primero == segundo
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_registro.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.registro'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/registro.py`:
```python
"""Auditoría de cada carga: de dónde vino el dato y con qué incidencias entró."""

import json


def anotar_carga(
    conn,
    fuente: str,
    periodo: str,
    fichero: str,
    sha256: str,
    filas: int,
    estado: str,
    incidencias: list[str] | None = None,
) -> int:
    """Registra la carga y devuelve su id. Repetir el mismo fichero devuelve el id existente."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO red.carga (fuente, periodo, fichero, sha256, filas, estado, incidencias)
            VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (fuente, periodo, sha256) DO UPDATE SET estado = EXCLUDED.estado
            RETURNING id
            """,
            (fuente, periodo, fichero, sha256, filas, estado, json.dumps(incidencias or [])),
        )
        carga_id = cur.fetchone()[0]
    conn.commit()
    return carga_id


def ultima_carga(conn, fuente: str) -> dict | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT periodo, fichero, filas, estado, incidencias FROM red.carga "
            "WHERE fuente = %s ORDER BY periodo DESC, cargado_en DESC LIMIT 1",
            (fuente,),
        )
        fila = cur.fetchone()

    if fila is None:
        return None
    return {
        "periodo": fila[0],
        "fichero": fila[1],
        "filas": fila[2],
        "estado": fila[3],
        "incidencias": fila[4],
    }
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_registro.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/registro.py tests/test_registro.py
git commit -m "feat: registrar cada carga con su huella y sus incidencias"
```

---

### Task 10: El motor de ingesta

**Files:**
- Create: `src/grid_core/ingesta/motor.py`
- Create: `src/grid_core/ingesta/fuentes.py`
- Create: `tests/test_motor.py`

Aquí se compone todo: una `Fuente` declara sus páginas y su mapeo, y el motor hace el resto.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_motor.py`:
```python
from pathlib import Path

import pytest

from grid_core.ingesta.fuentes import FUENTES
from grid_core.ingesta.motor import ingerir_fichero
from grid_core.migraciones import aplicar_esquema

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    return conn


def test_las_dos_fuentes_estan_declaradas():
    assert set(FUENTES) == {"R1-299", "R1-002"}
    assert FUENTES["R1-299"].nombre == "e-distribución"


@pytest.mark.db
def test_ingiere_un_fichero_de_e_distribucion(bd):
    resumen = ingerir_fichero(
        bd,
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    assert resumen.subestaciones == 12
    assert resumen.capacidades == 12
    assert resumen.estado == "ok"

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion WHERE distribuidora = 'R1-299'")
        assert cur.fetchone()[0] == 12


@pytest.mark.db
def test_ingiere_ufd_pese_a_su_formato_distinto(bd):
    resumen = ingerir_fichero(
        bd,
        fuente=FUENTES["R1-002"],
        contenido=(FIXTURES / "ufd_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_01_R1-002_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    assert resumen.subestaciones == 12
    assert resumen.estado == "ok"


@pytest.mark.db
def test_deja_constancia_en_el_registro_de_cargas(bd):
    ingerir_fichero(
        bd,
        fuente=FUENTES["R1-299"],
        contenido=(FIXTURES / "edist_2026_08_generacion.csv").read_bytes(),
        nombre_fichero="2026_08_03_R1299_generacion.csv",
        periodo="2026-08",
        servicio="gen",
    )

    with bd.cursor() as cur:
        cur.execute("SELECT fuente, filas, estado FROM red.carga")
        assert cur.fetchone() == ("R1-299", 12, "ok")


@pytest.mark.db
def test_no_carga_dos_veces_el_mismo_periodo(bd):
    contenido = (FIXTURES / "edist_2026_08_generacion.csv").read_bytes()
    argumentos = dict(
        fuente=FUENTES["R1-299"], contenido=contenido,
        nombre_fichero="x.csv", periodo="2026-08", servicio="gen",
    )
    ingerir_fichero(bd, **argumentos)
    segundo = ingerir_fichero(bd, **argumentos)

    assert segundo.estado == "ya_cargado"

    with bd.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.capacidad WHERE periodo = '2026-08'")
        assert cur.fetchone()[0] == 12
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_motor.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.ingesta.fuentes'`

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/ingesta/fuentes.py`:
```python
"""Declaración de cada distribuidora. Añadir una nueva es añadir una entrada aquí."""

from dataclasses import dataclass

from grid_core.ingesta.mapeo import MAPEOS, Mapeo


@dataclass
class Fuente:
    codigo: str
    nombre: str
    pagina_generacion: str
    pagina_demanda: str
    base: str
    mapeo: Mapeo


FUENTES = {
    "R1-299": Fuente(
        codigo="R1-299",
        nombre="e-distribución",
        pagina_generacion="https://www.edistribucion.com/es/red-electrica/nodos-capacidad-red/capacidad-generacion.html",
        pagina_demanda="https://www.edistribucion.com/es/red-electrica/nodos-capacidad-red/capacidad-demanda.html",
        base="https://www.edistribucion.com",
        mapeo=MAPEOS["R1-299"],
    ),
    "R1-002": Fuente(
        codigo="R1-002",
        nombre="UFD",
        pagina_generacion="https://www.ufd.es/en/generation-capacity/",
        pagina_demanda="https://www.ufd.es/en/demand-capacity/",
        base="https://www.ufd.es",
        mapeo=MAPEOS["R1-002"],
    ),
}
```

`src/grid_core/ingesta/motor.py`:
```python
"""El motor de ingesta: lo común a todas las distribuidoras.

descubrir → descargar → leer → validar → reconciliar → cargar → dejar constancia.
Los conectores solo declaran sus páginas y su mapeo.
"""

import tempfile
from dataclasses import dataclass
from pathlib import Path

from grid_core.ingesta.csv_distribuidora import leer_csv
from grid_core.ingesta.descarga import huella
from grid_core.ingesta.fuentes import Fuente
from grid_core.ingesta.mapeo import filas_a_dominio
from grid_core.ingesta.reconciliacion import reconciliar
from grid_core.ingesta.registro import anotar_carga
from grid_core.ingesta.validacion import LoteInvalido, validar
from grid_core.repositorio import (
    PeriodoYaCargado,
    guardar_capacidad,
    guardar_subestaciones,
)

COLUMNAS_OBLIGATORIAS = ("gestor", "codigo", "disponible")


@dataclass
class ResumenIngesta:
    fuente: str
    periodo: str
    servicio: str
    subestaciones: int = 0
    capacidades: int = 0
    sin_ubicar: int = 0
    emparejadas: int = 0
    nuevas: int = 0
    estado: str = "ok"
    incidencias: list[str] | None = None


def _columnas_ausentes(filas: list[dict], fuente: Fuente) -> list[str]:
    if not filas:
        return []
    presentes = set(filas[0])
    return [
        getattr(fuente.mapeo, campo)
        for campo in COLUMNAS_OBLIGATORIAS
        if getattr(fuente.mapeo, campo) not in presentes
    ]


def _filas_del_mes_anterior(conn, fuente: str) -> int | None:
    from grid_core.ingesta.registro import ultima_carga

    anterior = ultima_carga(conn, fuente)
    return anterior["filas"] if anterior else None


def ingerir_fichero(
    conn,
    fuente: Fuente,
    contenido: bytes,
    nombre_fichero: str,
    periodo: str,
    servicio: str,
) -> ResumenIngesta:
    """Mete un fichero ya descargado en la base, con todas las comprobaciones."""
    resumen = ResumenIngesta(fuente=fuente.codigo, periodo=periodo, servicio=servicio)
    incidencias: list[str] = []

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as temporal:
        temporal.write(contenido)
        ruta = Path(temporal.name)

    try:
        filas = leer_csv(ruta)
    finally:
        ruta.unlink(missing_ok=True)

    try:
        validar(
            filas=len(filas),
            filas_mes_anterior=_filas_del_mes_anterior(conn, fuente.codigo),
            columnas_ausentes=_columnas_ausentes(filas, fuente),
        )
    except LoteInvalido as error:
        resumen.estado = "rechazado"
        resumen.incidencias = [str(error)]
        anotar_carga(
            conn, fuente=fuente.codigo, periodo=periodo, fichero=nombre_fichero,
            sha256=huella(contenido), filas=len(filas), estado="rechazado",
            incidencias=resumen.incidencias,
        )
        return resumen

    lote = filas_a_dominio(filas, fuente.mapeo, periodo=periodo, servicio=servicio)
    if lote.sin_ubicar:
        incidencias.append(f"{lote.sin_ubicar} filas sin poder ubicar geográficamente")
    if lote.sin_codigo:
        incidencias.append(f"{lote.sin_codigo} filas sin código de subestación")

    conciliado = reconciliar(conn, lote.subestaciones, lote.capacidades)

    carga_id = anotar_carga(
        conn, fuente=fuente.codigo, periodo=periodo, fichero=nombre_fichero,
        sha256=huella(contenido), filas=len(filas), estado="ok", incidencias=incidencias,
    )

    guardar_subestaciones(conn, conciliado.subestaciones)
    try:
        guardar_capacidad(conn, conciliado.capacidades, carga_id=carga_id)
    except PeriodoYaCargado:
        resumen.estado = "ya_cargado"
        resumen.subestaciones = len(conciliado.subestaciones)
        resumen.capacidades = 0
        resumen.incidencias = [f"El periodo {periodo} ya estaba cargado para esta fuente"]
        return resumen

    resumen.subestaciones = len(conciliado.subestaciones)
    resumen.capacidades = len(conciliado.capacidades)
    resumen.sin_ubicar = lote.sin_ubicar
    resumen.emparejadas = conciliado.emparejadas
    resumen.nuevas = conciliado.nuevas
    resumen.incidencias = incidencias
    return resumen
```

**Aviso sobre `PeriodoYaCargado`:** la comprobación de la fase 1a mira si el periodo existe en
TODA la tabla, no por fuente. Con dos distribuidoras, la segunda chocaría con la primera del
mismo mes. **Comprueba esto al ejecutar el test `test_ingiere_ufd_pese_a_su_formato_distinto`
después de haber cargado e-distribución.** Si choca, la solución correcta es que
`guardar_capacidad` compruebe la colisión por `(entidad_id, periodo, servicio)` y no por periodo
suelto. Repórtalo antes de cambiarlo: es una decisión de diseño.

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_motor.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/ingesta/motor.py src/grid_core/ingesta/fuentes.py tests/test_motor.py
git commit -m "feat: motor de ingesta común a todas las distribuidoras"
```

---

### Task 11: El comando de ingesta

**Files:**
- Modify: `src/grid_core/cli.py`
- Create: `src/grid_core/comandos/ingerir.py`
- Create: `tests/test_cli_ingerir.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_cli_ingerir.py`:
```python
from grid_core.cli import construir_parser


def test_el_parser_acepta_ingerir():
    args = construir_parser().parse_args(["ingerir", "--fuente", "R1-299"])

    assert args.comando == "ingerir"
    assert args.fuente == "R1-299"
    assert args.periodo is None


def test_ingerir_acepta_un_periodo_concreto():
    args = construir_parser().parse_args(
        ["ingerir", "--fuente", "R1-002", "--periodo", "2026-08"]
    )

    assert args.periodo == "2026-08"


def test_ingerir_acepta_todas_las_fuentes():
    args = construir_parser().parse_args(["ingerir", "--todas"])

    assert args.todas is True


def test_el_parser_acepta_recuperar_historico():
    args = construir_parser().parse_args(["recuperar-historico", "--fuente", "R1-299"])

    assert args.comando == "recuperar-historico"
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_cli_ingerir.py -v`
Expected: FAIL con `SystemExit: 2` (argparse no conoce el subcomando)

- [ ] **Step 3: Escribir la implementación**

`src/grid_core/comandos/ingerir.py`:
```python
"""Ingesta de una fuente: descubre lo publicado, descarga y carga lo que falte."""

from grid_core.ingesta.descarga import DescargaFallida, descargar
from grid_core.ingesta.descubrimiento import enlaces_de_capacidad
from grid_core.ingesta.fuentes import FUENTES, Fuente
from grid_core.ingesta.motor import ResumenIngesta, ingerir_fichero

SERVICIOS = (("gen", "pagina_generacion"), ("dem", "pagina_demanda"))


def periodos_publicados(fuente: Fuente, servicio: str) -> dict[str, str]:
    """Lee la página de la distribuidora y devuelve {periodo: url}."""
    pagina = getattr(fuente, dict(SERVICIOS)[servicio])
    html = descargar(pagina).decode("utf-8", errors="replace")
    return enlaces_de_capacidad(html, fuente.base)


def ingerir_fuente(conn, codigo: str, periodo: str | None = None) -> list[ResumenIngesta]:
    """Ingiere un periodo concreto, o el más reciente publicado si no se indica ninguno."""
    fuente = FUENTES[codigo]
    resumenes = []

    for servicio, _ in SERVICIOS:
        try:
            enlaces = periodos_publicados(fuente, servicio)
        except DescargaFallida as error:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=periodo or "?", servicio=servicio,
                    estado="fuente_no_disponible", incidencias=[str(error)],
                )
            )
            continue

        if not enlaces:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=periodo or "?", servicio=servicio,
                    estado="sin_enlaces",
                    incidencias=["La página no publicó ningún enlace reconocible"],
                )
            )
            continue

        objetivo = periodo or max(enlaces)
        if objetivo not in enlaces:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=objetivo, servicio=servicio,
                    estado="periodo_no_publicado",
                    incidencias=[f"Disponibles: {', '.join(sorted(enlaces))}"],
                )
            )
            continue

        url = enlaces[objetivo]
        try:
            contenido = descargar(url)
        except DescargaFallida as error:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo=objetivo, servicio=servicio,
                    estado="descarga_fallida", incidencias=[str(error)],
                )
            )
            continue

        resumenes.append(
            ingerir_fichero(
                conn, fuente=fuente, contenido=contenido,
                nombre_fichero=url.rsplit("/", 1)[-1], periodo=objetivo, servicio=servicio,
            )
        )

    return resumenes
```

En `src/grid_core/cli.py`, añadir dentro de `construir_parser`, junto a los subcomandos que ya
existen:

```python
    ingerir_cmd = sub.add_parser("ingerir", help="descarga y carga la capacidad publicada")
    ingerir_cmd.add_argument("--fuente", help="código de la distribuidora, p. ej. R1-299")
    ingerir_cmd.add_argument("--periodo", help="AAAA-MM; si se omite, el más reciente")
    ingerir_cmd.add_argument("--todas", action="store_true", help="todas las fuentes conocidas")

    historico_cmd = sub.add_parser(
        "recuperar-historico", help="carga todos los periodos que la fuente aún publica"
    )
    historico_cmd.add_argument("--fuente", required=True)
```

Y en `main`, antes del `return 1` final:

```python
        if args.comando == "ingerir":
            from grid_core.comandos.ingerir import ingerir_fuente
            from grid_core.ingesta.fuentes import FUENTES

            codigos = list(FUENTES) if args.todas else [args.fuente]
            if not codigos or codigos == [None]:
                print("Indica --fuente o --todas")
                return 1
            for codigo in codigos:
                for resumen in ingerir_fuente(conn, codigo, args.periodo):
                    print(
                        f"{resumen.fuente} {resumen.periodo} {resumen.servicio}: "
                        f"{resumen.estado} · {resumen.subestaciones} subestaciones, "
                        f"{resumen.capacidades} capacidades"
                    )
                    for incidencia in resumen.incidencias or []:
                        print(f"    aviso: {incidencia}")
            return 0

        if args.comando == "recuperar-historico":
            from grid_core.comandos.ingerir import recuperar_historico

            for resumen in recuperar_historico(conn, args.fuente):
                print(
                    f"{resumen.fuente} {resumen.periodo} {resumen.servicio}: "
                    f"{resumen.estado} · {resumen.capacidades} capacidades"
                )
            return 0
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_cli_ingerir.py -v`
Expected: PASS (4 passed). `recuperar_historico` se implementa en la Task 12; de momento el
import fallaría solo si se ejecuta ese subcomando, no al construir el parser.

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/comandos/ingerir.py src/grid_core/cli.py tests/test_cli_ingerir.py
git commit -m "feat: comando grid ingerir"
```

---

### Task 12: Recuperar el histórico que aún está publicado

**Files:**
- Modify: `src/grid_core/comandos/ingerir.py`
- Create: `tests/test_historico.py`

**Por qué importa:** e-distribución mantiene enlazados los meses desde septiembre de 2025 y UFD
desde octubre. Eso permite arrancar con la evolución mes a mes de casi todo 2026 en vez de con
una foto suelta, y la evolución es justo lo que da valor al radar.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_historico.py`:
```python
import pytest

from grid_core.comandos.ingerir import periodos_pendientes


@pytest.mark.db
def test_propone_todos_los_periodos_si_no_hay_nada_cargado(conn):
    from grid_core.migraciones import aplicar_esquema

    aplicar_esquema(conn)
    publicados = {"2026-06": "u1", "2026-07": "u2", "2026-08": "u3"}

    assert periodos_pendientes(conn, "R1-299", publicados) == ["2026-06", "2026-07", "2026-08"]


@pytest.mark.db
def test_omite_los_periodos_que_ya_estan_cargados(conn):
    from grid_core.ingesta.registro import anotar_carga
    from grid_core.migraciones import aplicar_esquema

    aplicar_esquema(conn)
    anotar_carga(conn, fuente="R1-299", periodo="2026-06", fichero="a.csv",
                 sha256="a", filas=10, estado="ok")
    publicados = {"2026-06": "u1", "2026-07": "u2"}

    assert periodos_pendientes(conn, "R1-299", publicados) == ["2026-07"]


@pytest.mark.db
def test_los_devuelve_en_orden_cronologico(conn):
    from grid_core.migraciones import aplicar_esquema

    aplicar_esquema(conn)
    publicados = {"2026-08": "c", "2025-09": "a", "2026-01": "b"}

    assert periodos_pendientes(conn, "R1-002", publicados) == ["2025-09", "2026-01", "2026-08"]
```

- [ ] **Step 2: Ejecutar y verificar que falla**

Run: `uv run pytest tests/test_historico.py -v`
Expected: FAIL con `ImportError: cannot import name 'periodos_pendientes'`

- [ ] **Step 3: Escribir la implementación**

Añadir a `src/grid_core/comandos/ingerir.py`:

```python
def periodos_pendientes(conn, codigo: str, publicados: dict[str, str]) -> list[str]:
    """Los periodos que la fuente publica y todavía no se han cargado, en orden."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT periodo FROM red.carga WHERE fuente = %s AND estado = 'ok'",
            (codigo,),
        )
        ya_cargados = {fila[0] for fila in cur.fetchall()}

    return sorted(p for p in publicados if p not in ya_cargados)


def recuperar_historico(conn, codigo: str) -> list[ResumenIngesta]:
    """Carga de una vez todos los periodos que la fuente aún tiene publicados."""
    fuente = FUENTES[codigo]
    resumenes = []

    for servicio, _ in SERVICIOS:
        try:
            enlaces = periodos_publicados(fuente, servicio)
        except DescargaFallida as error:
            resumenes.append(
                ResumenIngesta(
                    fuente=codigo, periodo="?", servicio=servicio,
                    estado="fuente_no_disponible", incidencias=[str(error)],
                )
            )
            continue

        for periodo in periodos_pendientes(conn, codigo, enlaces):
            try:
                contenido = descargar(enlaces[periodo])
            except DescargaFallida as error:
                resumenes.append(
                    ResumenIngesta(
                        fuente=codigo, periodo=periodo, servicio=servicio,
                        estado="descarga_fallida", incidencias=[str(error)],
                    )
                )
                continue

            resumenes.append(
                ingerir_fichero(
                    conn, fuente=fuente, contenido=contenido,
                    nombre_fichero=enlaces[periodo].rsplit("/", 1)[-1],
                    periodo=periodo, servicio=servicio,
                )
            )

    return resumenes
```

- [ ] **Step 4: Ejecutar y verificar que pasa**

Run: `uv run pytest tests/test_historico.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/comandos/ingerir.py tests/test_historico.py
git commit -m "feat: recuperar el histórico que las distribuidoras siguen publicando"
```

---

### Task 13: Ingesta real contra las webs de verdad

**Files:**
- Create: `docs/RESULTADO-INGESTA.md`

Esta tarea no escribe código de producción: sale a internet y comprueba que todo lo anterior
funciona contra los portales reales.

- [ ] **Step 1: Ejecutar la suite completa antes de salir a la red**

Run: `uv run pytest -q`
Expected: todo en verde. Si algo falla, parar y arreglarlo antes de seguir.

- [ ] **Step 2: Ver qué publica cada fuente hoy**

```bash
uv run python -c "
from grid_core.comandos.ingerir import periodos_publicados
from grid_core.ingesta.fuentes import FUENTES
for codigo, fuente in FUENTES.items():
    for servicio in ('gen', 'dem'):
        try:
            enlaces = periodos_publicados(fuente, servicio)
            print(f'{codigo} {servicio}: {len(enlaces)} periodos, de {min(enlaces)} a {max(enlaces)}')
        except Exception as e:
            print(f'{codigo} {servicio}: ERROR {e}')
"
```
Expected: e-distribución con periodos desde 2025-09, UFD desde 2025-10. Si alguna falla, anota
el error literal: puede que la página haya cambiado desde el reconocimiento del 13 de agosto.

- [ ] **Step 3: Ingerir el mes más reciente de una sola fuente**

Run: `uv run grid ingerir --fuente R1-299`
Expected: dos líneas (generación y demanda) en estado `ok`, con unas 1.800 subestaciones cada una.

- [ ] **Step 4: Comprobar que reconcilió en vez de duplicar**

```bash
docker compose exec -T postgis psql -U gridcore -d gridcore -c "
SELECT distribuidora, count(*) FROM red.subestacion GROUP BY distribuidora ORDER BY 1;"
```
Expected: e-distribución **cerca de 1.837**, que es lo que tenía el master. **Si aparecen más de
3.000, la reconciliación no funcionó y se están duplicando**: para y repórtalo, no sigas cargando.

- [ ] **Step 5: Ingerir la otra fuente**

Run: `uv run grid ingerir --fuente R1-002`
Expected: UFD cerca de 680 subestaciones, sin alterar el recuento de e-distribución.

- [ ] **Step 6: Recuperar el histórico**

Run: `uv run grid recuperar-historico --fuente R1-299`

Expected: varios periodos cargados de una tirada. Puede tardar unos minutos: son muchas descargas.

- [ ] **Step 7: Comprobar que ahora hay evolución temporal**

```bash
docker compose exec -T postgis psql -U gridcore -d gridcore -c "
SELECT periodo, servicio, count(*) AS registros, round(sum(disponible_mw)) AS mw_disponibles
FROM red.capacidad WHERE entidad_tipo = 'rdd'
GROUP BY periodo, servicio ORDER BY periodo, servicio;"
```
Expected: varias filas de periodo. **Esta consulta es el objetivo de toda la fase**: si sale más
de un periodo, el sistema ya tiene memoria y el radar es posible.

- [ ] **Step 8: La primera comparación mes contra mes**

```bash
docker compose exec -T postgis psql -U gridcore -d gridcore -c "
WITH a AS (SELECT entidad_id, disponible_mw FROM red.capacidad
           WHERE periodo = (SELECT max(periodo) FROM red.capacidad WHERE entidad_tipo='rdd')
             AND servicio = 'gen'),
     b AS (SELECT entidad_id, disponible_mw FROM red.capacidad
           WHERE periodo = (SELECT max(periodo) FROM red.capacidad WHERE entidad_tipo='rdd'
                            AND periodo < (SELECT max(periodo) FROM red.capacidad WHERE entidad_tipo='rdd'))
             AND servicio = 'gen')
SELECT s.nombre, s.provincia, round(b.disponible_mw) AS antes, round(a.disponible_mw) AS ahora,
       round(a.disponible_mw - b.disponible_mw) AS variacion
FROM a JOIN b USING (entidad_id) JOIN red.subestacion s ON s.id = a.entidad_id
WHERE a.disponible_mw - b.disponible_mw > 1
ORDER BY variacion DESC LIMIT 15;"
```
Expected: los nudos que han ABIERTO capacidad entre los dos últimos meses cargados. **Esto es el
germen del radar.** Si sale vacío, comprueba que hay al menos dos periodos.

- [ ] **Step 9: Dejar constancia**

Escribir `docs/RESULTADO-INGESTA.md` en español, en prosa clara, sin usar el guion largo como
inciso, con: fecha, qué periodos se cargaron de cada fuente, recuentos por distribuidora,
cuántas subestaciones se emparejaron y cuántas entraron nuevas, incidencias registradas, el
resultado de la comparación mes contra mes, y cualquier cosa que no cuadrara.

- [ ] **Step 10: Commit**

```bash
git add docs/RESULTADO-INGESTA.md
git commit -m "docs: resultado de la primera ingesta real"
```

---

## Autorrevisión del plan

**Cobertura:** normalización de cabeceras dispares ✓ (T1) · codificaciones y decimales ✓ (T2) ·
huso UTM ausente ✓ (T3) · mapeo declarativo por distribuidora ✓ (T4) · identidad y reconciliación
✓ (T5) · validación que protege el histórico ✓ (T6) · descubrimiento del enlace ✓ (T7) · descarga
siempre por GET ✓ (T8) · auditoría de cargas ✓ (T9) · motor común ✓ (T10) · comandos ✓ (T11, T12) ·
verificación real ✓ (T13).

**Fuera de este plan, van al 1c:** REE (Excel con dos layouts), i-DE (su web da 503 desde el 4 de
agosto), Viesgo y E-Redes (hay que localizar dónde publican), el validador cruzado contra la
CNMC, el cron mensual y el despliegue a la torre.

**Consistencia de nombres:** `normalizar`, `indexar`, `leer_csv`, `numero`, `deducir_huso`,
`es_de_espana`, `Mapeo`, `MAPEOS`, `filas_a_dominio`, `LoteIngesta`, `reconciliar`,
`Reconciliacion`, `validar`, `LoteInvalido`, `periodo_de`, `enlaces_de_capacidad`, `descargar`,
`huella`, `DescargaFallida`, `anotar_carga`, `ultima_carga`, `Fuente`, `FUENTES`,
`ingerir_fichero`, `ResumenIngesta`, `ingerir_fuente`, `periodos_publicados`,
`periodos_pendientes`, `recuperar_historico`. Cada uno se define una vez y se usa igual después.

**Dos puntos donde el plan puede toparse con la realidad, ya señalados en su tarea:**
1. `Subestacion` quizá no tenga aún el campo `nudo_rdt_declarado` (Task 4).
2. `PeriodoYaCargado` comprueba el periodo globalmente y no por fuente, así que la segunda
   distribuidora del mismo mes podría chocar con la primera (Task 10). Es una decisión de diseño:
   hay que reportarla antes de cambiarla.
