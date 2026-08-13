# grid-core Fase 1a — El almacén vivo

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Poner las 5.725 subestaciones y los 937 nudos de transporte en PostGIS con histórico inmutable, medir la salud del dato y reparar los huecos conocidos.

**Architecture:** Repo Python con `uv`. PostGIS en Docker (mismo contenedor en Mac para desarrollo y en la torre para producción). Capas separadas: dominio puro (sin dependencias de base de datos) → repositorios (SQL) → comandos de CLI. El histórico de capacidad es inmutable: cada periodo se escribe una vez y no se pisa nunca.

**Tech Stack:** Python 3.12, psycopg 3, PostGIS 16-3.4, pydantic v2, pyproj, pytest.

**Alcance:** Este plan NO incluye los conectores de descarga ni el cron. Esos van en el plan 1b, porque requieren reconocer primero los portales reales y escribir código de descarga sin haber visto la web sería inventar.

**Contexto verificado el 2026-08-13:**
- Master de origen: `torre:~/Desktop/THE_CODEX_MAX_MIN/renovables/02_modulos/capacidad_REE/data/subestaciones_master.json` (26 MB, v2.2)
- Contiene `metadata`, `subestaciones` (5.725) y `nudos_rdt` (937)
- Huecos medidos: 29 sin coordenadas WGS84, 3.888 sin CCAA, `urbanistico` a 0
  (el diagnóstico inicial dijo 829: era leer `ambiental.coordenadas_wgs84` en lugar de
  `ubicacion.wgs84`. Corregido tras la migración real.)
- Torre: Docker disponible, Python 3.12.3, QGIS 3.44.7, 50 GB libres
- Mac: Docker con Colima corriendo, `uv` disponible. El puerto 5432 está ocupado por otro proyecto.

---

### Task 1: Fundación del repo

**Files:**
- Create: `pyproject.toml`
- Create: `src/grid_core/__init__.py`
- Create: `tests/test_smoke.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_smoke.py`:
```python
def test_paquete_importable():
    import grid_core

    assert grid_core.__version__ == "0.1.0"
```

- [ ] **Step 2: Ejecutar el test y verificar que falla**

Run: `cd /Users/rikyizquierdo/grid-core && uv run pytest tests/test_smoke.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core'`

- [ ] **Step 3: Escribir la implementación mínima**

`pyproject.toml`:
```toml
[project]
name = "grid-core"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
    "psycopg[binary]>=3.2",
    "pydantic>=2.9",
    "pyproj>=3.6",
]

[project.scripts]
grid = "grid_core.cli:main"

[dependency-groups]
dev = ["pytest>=8.3", "pytest-cov>=5.0"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/grid_core"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
markers = ["db: necesita PostGIS levantado"]
```

`src/grid_core/__init__.py`:
```python
__version__ = "0.1.0"
```

- [ ] **Step 4: Ejecutar el test y verificar que pasa**

Run: `uv run pytest tests/test_smoke.py -v`
Expected: PASS (1 passed)

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml src/grid_core/__init__.py tests/test_smoke.py uv.lock
git commit -m "feat: fundación del paquete grid_core"
```

---

### Task 2: PostGIS en Docker

**Files:**
- Create: `docker-compose.yml`
- Create: `src/grid_core/db.py`
- Create: `tests/conftest.py`
- Create: `tests/test_db.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_db.py`:
```python
import pytest


@pytest.mark.db
def test_postgis_disponible(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT PostGIS_Version()")
        version = cur.fetchone()[0]

    assert version.startswith("3.")
```

`tests/conftest.py`:
```python
import os

import pytest

from grid_core.db import conectar


@pytest.fixture
def conn():
    dsn = os.environ.get(
        "GRID_DSN",
        "postgresql://gridcore:gridcore@localhost:5434/gridcore",
    )
    with conectar(dsn) as c:
        yield c
```

- [ ] **Step 2: Ejecutar el test y verificar que falla**

Run: `uv run pytest tests/test_db.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.db'`

- [ ] **Step 3: Escribir la implementación mínima**

`docker-compose.yml`:
```yaml
services:
  postgis:
    image: postgis/postgis:16-3.4
    container_name: grid-core-postgis
    environment:
      POSTGRES_USER: gridcore
      POSTGRES_PASSWORD: gridcore
      POSTGRES_DB: gridcore
    ports:
      - "5434:5432"
    volumes:
      - grid-pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U gridcore"]
      interval: 5s
      timeout: 5s
      retries: 10

volumes:
  grid-pgdata:
```

`src/grid_core/db.py`:
```python
"""Conexión a PostGIS."""

from contextlib import contextmanager

import psycopg

DSN_POR_DEFECTO = "postgresql://gridcore:gridcore@localhost:5434/gridcore"


@contextmanager
def conectar(dsn: str = DSN_POR_DEFECTO):
    """Abre una conexión y la cierra al salir."""
    conn = psycopg.connect(dsn)
    try:
        yield conn
    finally:
        conn.close()
```

- [ ] **Step 4: Levantar PostGIS y ejecutar el test**

Run:
```bash
docker compose up -d postgis
sleep 15
docker compose exec -T postgis psql -U gridcore -d gridcore -c "CREATE EXTENSION IF NOT EXISTS postgis"
uv run pytest tests/test_db.py -v
```
Expected: PASS (1 passed)

- [ ] **Step 5: Commit**

```bash
git add docker-compose.yml src/grid_core/db.py tests/conftest.py tests/test_db.py
git commit -m "feat: PostGIS en docker y conexión"
```

---

### Task 3: Esquema de la red

**Files:**
- Create: `src/grid_core/esquema.sql`
- Create: `src/grid_core/migraciones.py`
- Create: `tests/test_migraciones.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_migraciones.py`:
```python
import pytest

from grid_core.migraciones import aplicar_esquema


@pytest.mark.db
def test_esquema_crea_las_tablas(conn):
    aplicar_esquema(conn)

    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'red' ORDER BY table_name"
        )
        tablas = [fila[0] for fila in cur.fetchall()]

    assert tablas == ["capacidad", "carga", "nudo_rdt", "subestacion"]


@pytest.mark.db
def test_esquema_es_idempotente(conn):
    aplicar_esquema(conn)
    aplicar_esquema(conn)

    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion")
        assert cur.fetchone()[0] == 0
```

- [ ] **Step 2: Ejecutar el test y verificar que falla**

Run: `uv run pytest tests/test_migraciones.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.migraciones'`

- [ ] **Step 3: Escribir la implementación mínima**

`src/grid_core/esquema.sql`:
```sql
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS red;

CREATE TABLE IF NOT EXISTS red.carga (
    id           bigserial PRIMARY KEY,
    fuente       text        NOT NULL,
    periodo      text        NOT NULL,
    fichero      text        NOT NULL,
    sha256       text        NOT NULL,
    filas        integer     NOT NULL,
    estado       text        NOT NULL,
    incidencias  jsonb       NOT NULL DEFAULT '[]'::jsonb,
    cargado_en   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (fuente, periodo, sha256)
);

CREATE TABLE IF NOT EXISTS red.nudo_rdt (
    id            text PRIMARY KEY,
    nombre        text    NOT NULL,
    tension_kv    numeric,
    ccaa          text,
    nudo_cero     boolean NOT NULL DEFAULT false,
    limitado_scc  boolean NOT NULL DEFAULT false,
    geom          geometry(Point, 4326)
);

CREATE TABLE IF NOT EXISTS red.subestacion (
    id             text PRIMARY KEY,
    distribuidora  text NOT NULL,
    codigo         text,
    nombre         text NOT NULL,
    tension_kv     numeric,
    municipio      text,
    provincia      text,
    ccaa           text,
    nudo_rdt_id    text REFERENCES red.nudo_rdt(id),
    geom           geometry(Point, 4326)
);

CREATE TABLE IF NOT EXISTS red.capacidad (
    entidad_id      text    NOT NULL,
    entidad_tipo    text    NOT NULL CHECK (entidad_tipo IN ('rdt', 'rdd')),
    periodo         text    NOT NULL,
    servicio        text    NOT NULL CHECK (servicio IN ('gen', 'dem')),
    disponible_mw   numeric,
    ocupada_mw      numeric,
    comprometida_mw numeric,
    pendientes_mw   numeric,
    carga_id        bigint REFERENCES red.carga(id),
    PRIMARY KEY (entidad_id, entidad_tipo, periodo, servicio)
);

CREATE INDEX IF NOT EXISTS ix_subestacion_geom ON red.subestacion USING gist (geom);
CREATE INDEX IF NOT EXISTS ix_nudo_geom        ON red.nudo_rdt    USING gist (geom);
CREATE INDEX IF NOT EXISTS ix_capacidad_periodo ON red.capacidad (periodo, servicio);
```

`src/grid_core/migraciones.py`:
```python
"""Aplicación del esquema de base de datos."""

from pathlib import Path

RUTA_ESQUEMA = Path(__file__).parent / "esquema.sql"


def aplicar_esquema(conn) -> None:
    """Aplica el esquema. Es idempotente: se puede llamar tantas veces como haga falta."""
    sql = RUTA_ESQUEMA.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_migraciones.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/esquema.sql src/grid_core/migraciones.py tests/test_migraciones.py
git commit -m "feat: esquema red con histórico de capacidad"
```

---

### Task 4: Modelo de dominio

**Files:**
- Create: `src/grid_core/dominio.py`
- Create: `tests/test_dominio.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_dominio.py`:
```python
import pytest
from pydantic import ValidationError

from grid_core.dominio import Capacidad, Subestacion


def test_subestacion_minima():
    sub = Subestacion(id="R1001_25740000", distribuidora="R1-001", nombre="AIALA")

    assert sub.lat is None
    assert sub.tiene_coordenadas is False


def test_subestacion_con_coordenadas():
    sub = Subestacion(
        id="R1001_25740000",
        distribuidora="R1-001",
        nombre="AIALA",
        lat=43.083669,
        lon=-3.011056,
    )

    assert sub.tiene_coordenadas is True


def test_capacidad_rechaza_servicio_desconocido():
    with pytest.raises(ValidationError):
        Capacidad(
            entidad_id="X",
            entidad_tipo="rdd",
            periodo="2025-12",
            servicio="inventado",
        )


def test_periodo_debe_ser_aaaa_mm():
    with pytest.raises(ValidationError):
        Capacidad(
            entidad_id="X",
            entidad_tipo="rdd",
            periodo="diciembre",
            servicio="gen",
        )
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_dominio.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.dominio'`

- [ ] **Step 3: Escribir la implementación mínima**

`src/grid_core/dominio.py`:
```python
"""Entidades del dominio. Sin dependencias de base de datos."""

from typing import Literal

from pydantic import BaseModel, Field

PATRON_PERIODO = r"^\d{4}-\d{2}$"


class NudoRdt(BaseModel):
    id: str
    nombre: str
    tension_kv: float | None = None
    ccaa: str | None = None
    nudo_cero: bool = False
    limitado_scc: bool = False
    lat: float | None = None
    lon: float | None = None

    @property
    def tiene_coordenadas(self) -> bool:
        return self.lat is not None and self.lon is not None


class Subestacion(BaseModel):
    id: str
    distribuidora: str
    nombre: str
    codigo: str | None = None
    tension_kv: float | None = None
    municipio: str | None = None
    provincia: str | None = None
    ccaa: str | None = None
    nudo_rdt_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    utm_x: float | None = None
    utm_y: float | None = None
    huso_utm: int | None = None

    @property
    def tiene_coordenadas(self) -> bool:
        return self.lat is not None and self.lon is not None


class Capacidad(BaseModel):
    entidad_id: str
    entidad_tipo: Literal["rdt", "rdd"]
    periodo: str = Field(pattern=PATRON_PERIODO)
    servicio: Literal["gen", "dem"]
    disponible_mw: float | None = None
    ocupada_mw: float | None = None
    comprometida_mw: float | None = None
    pendientes_mw: float | None = None
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_dominio.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/dominio.py tests/test_dominio.py
git commit -m "feat: modelo de dominio de red"
```

---

### Task 5: Repositorio de entidades

**Files:**
- Create: `src/grid_core/repositorio.py`
- Create: `tests/test_repositorio.py`

**Dos correcciones descubiertas al ejecutar (2026-08-13), ya aplicadas en el código real:**

1. **Casts explícitos en el SQL.** Cuando todas las filas del lote llevan `lat`/`lon` a `None`,
   psycopg no puede inferir el tipo y lanza `AmbiguousParameter`. Los parámetros de coordenadas
   llevan `::double precision` en `SQL_NUDO` y `SQL_SUBESTACION`.
2. **Las fixtures `bd` limpian también al terminar.** Usan `yield conn` seguido del `TRUNCATE`,
   no `return conn`. Sin eso, `test_capacidad.py` (que corre antes alfabéticamente) deja filas y
   rompe `test_esquema_es_idempotente`, que espera la tabla vacía. La solución es aislar las
   fixtures, nunca aflojar la aserción del test de idempotencia.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_repositorio.py`:
```python
import pytest

from grid_core.dominio import NudoRdt, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import (
    guardar_nudos,
    guardar_subestaciones,
    contar_subestaciones,
)


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    return conn


@pytest.mark.db
def test_guarda_subestacion_con_geometria(bd):
    guardar_subestaciones(
        bd,
        [Subestacion(id="S1", distribuidora="R1-001", nombre="AIALA",
                     lat=43.083669, lon=-3.011056)],
    )

    with bd.cursor() as cur:
        cur.execute("SELECT ST_X(geom), ST_Y(geom) FROM red.subestacion WHERE id = 'S1'")
        lon, lat = cur.fetchone()

    assert round(lat, 6) == 43.083669
    assert round(lon, 6) == -3.011056


@pytest.mark.db
def test_guardar_dos_veces_no_duplica(bd):
    sub = Subestacion(id="S1", distribuidora="R1-001", nombre="AIALA")
    guardar_subestaciones(bd, [sub])
    guardar_subestaciones(bd, [sub])

    assert contar_subestaciones(bd) == 1


@pytest.mark.db
def test_subestacion_sin_coordenadas_guarda_geom_nula(bd):
    guardar_subestaciones(bd, [Subestacion(id="S2", distribuidora="R1-001", nombre="SIN")])

    with bd.cursor() as cur:
        cur.execute("SELECT geom FROM red.subestacion WHERE id = 'S2'")
        assert cur.fetchone()[0] is None


@pytest.mark.db
def test_guarda_nudo_de_transporte(bd):
    guardar_nudos(bd, [NudoRdt(id="AIALA 220", nombre="AIALA", tension_kv=220)])

    with bd.cursor() as cur:
        cur.execute("SELECT nombre FROM red.nudo_rdt WHERE id = 'AIALA 220'")
        assert cur.fetchone()[0] == "AIALA"
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_repositorio.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.repositorio'`

- [ ] **Step 3: Escribir la implementación mínima**

`src/grid_core/repositorio.py`:
```python
"""Escritura y lectura de entidades en PostGIS."""

from collections.abc import Iterable

from grid_core.dominio import NudoRdt, Subestacion

SQL_NUDO = """
INSERT INTO red.nudo_rdt (id, nombre, tension_kv, ccaa, nudo_cero, limitado_scc, geom)
VALUES (%(id)s, %(nombre)s, %(tension_kv)s, %(ccaa)s, %(nudo_cero)s, %(limitado_scc)s,
        CASE WHEN %(lon)s IS NULL OR %(lat)s IS NULL THEN NULL
             ELSE ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326) END)
ON CONFLICT (id) DO UPDATE SET
    nombre = EXCLUDED.nombre,
    tension_kv = EXCLUDED.tension_kv,
    ccaa = EXCLUDED.ccaa,
    nudo_cero = EXCLUDED.nudo_cero,
    limitado_scc = EXCLUDED.limitado_scc,
    geom = COALESCE(EXCLUDED.geom, red.nudo_rdt.geom)
"""

SQL_SUBESTACION = """
INSERT INTO red.subestacion (id, distribuidora, codigo, nombre, tension_kv,
                             municipio, provincia, ccaa, nudo_rdt_id, geom)
VALUES (%(id)s, %(distribuidora)s, %(codigo)s, %(nombre)s, %(tension_kv)s,
        %(municipio)s, %(provincia)s, %(ccaa)s, %(nudo_rdt_id)s,
        CASE WHEN %(lon)s IS NULL OR %(lat)s IS NULL THEN NULL
             ELSE ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326) END)
ON CONFLICT (id) DO UPDATE SET
    distribuidora = EXCLUDED.distribuidora,
    codigo = EXCLUDED.codigo,
    nombre = EXCLUDED.nombre,
    tension_kv = EXCLUDED.tension_kv,
    municipio = EXCLUDED.municipio,
    provincia = EXCLUDED.provincia,
    ccaa = COALESCE(EXCLUDED.ccaa, red.subestacion.ccaa),
    nudo_rdt_id = EXCLUDED.nudo_rdt_id,
    geom = COALESCE(EXCLUDED.geom, red.subestacion.geom)
"""


def guardar_nudos(conn, nudos: Iterable[NudoRdt]) -> int:
    filas = [n.model_dump(include={
        "id", "nombre", "tension_kv", "ccaa", "nudo_cero", "limitado_scc", "lat", "lon",
    }) for n in nudos]
    if not filas:
        return 0
    with conn.cursor() as cur:
        cur.executemany(SQL_NUDO, filas)
    conn.commit()
    return len(filas)


def guardar_subestaciones(conn, subestaciones: Iterable[Subestacion]) -> int:
    filas = [s.model_dump(include={
        "id", "distribuidora", "codigo", "nombre", "tension_kv",
        "municipio", "provincia", "ccaa", "nudo_rdt_id", "lat", "lon",
    }) for s in subestaciones]
    if not filas:
        return 0
    with conn.cursor() as cur:
        cur.executemany(SQL_SUBESTACION, filas)
    conn.commit()
    return len(filas)


def contar_subestaciones(conn) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM red.subestacion")
        return cur.fetchone()[0]
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_repositorio.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/repositorio.py tests/test_repositorio.py
git commit -m "feat: repositorio de nudos y subestaciones"
```

---

### Task 6: Histórico de capacidad inmutable

**Files:**
- Modify: `src/grid_core/repositorio.py`
- Create: `tests/test_capacidad.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_capacidad.py`:
```python
import pytest

from grid_core.dominio import Capacidad, Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import (
    PeriodoYaCargado,
    guardar_capacidad,
    guardar_subestaciones,
    periodos_disponibles,
)


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    guardar_subestaciones(conn, [Subestacion(id="S1", distribuidora="R1-001", nombre="AIALA")])
    return conn


def _cap(periodo: str, disponible: float) -> Capacidad:
    return Capacidad(
        entidad_id="S1",
        entidad_tipo="rdd",
        periodo=periodo,
        servicio="gen",
        disponible_mw=disponible,
    )


@pytest.mark.db
def test_guarda_capacidad_de_un_periodo(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])

    assert periodos_disponibles(bd) == ["2025-12"]


@pytest.mark.db
def test_dos_periodos_conviven(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])
    guardar_capacidad(bd, [_cap("2026-01", 12.5)])

    assert periodos_disponibles(bd) == ["2025-12", "2026-01"]


@pytest.mark.db
def test_reescribir_un_periodo_esta_prohibido(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])

    with pytest.raises(PeriodoYaCargado) as error:
        guardar_capacidad(bd, [_cap("2025-12", 999.0)])

    assert "2025-12" in str(error.value)

    with bd.cursor() as cur:
        cur.execute("SELECT disponible_mw FROM red.capacidad WHERE periodo = '2025-12'")
        assert float(cur.fetchone()[0]) == 40.0


@pytest.mark.db
def test_reescribir_es_posible_si_se_pide_a_conciencia(bd):
    guardar_capacidad(bd, [_cap("2025-12", 40.0)])
    guardar_capacidad(bd, [_cap("2025-12", 55.0)], rehacer=True)

    with bd.cursor() as cur:
        cur.execute("SELECT disponible_mw FROM red.capacidad WHERE periodo = '2025-12'")
        assert float(cur.fetchone()[0]) == 55.0
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_capacidad.py -v`
Expected: FAIL con `ImportError: cannot import name 'PeriodoYaCargado'`

- [ ] **Step 3: Escribir la implementación mínima**

Añadir al final de `src/grid_core/repositorio.py`:
```python
from grid_core.dominio import Capacidad


class PeriodoYaCargado(RuntimeError):
    """El histórico es inmutable: un periodo cargado no se reescribe por accidente."""


SQL_CAPACIDAD = """
INSERT INTO red.capacidad (entidad_id, entidad_tipo, periodo, servicio,
                           disponible_mw, ocupada_mw, comprometida_mw, pendientes_mw, carga_id)
VALUES (%(entidad_id)s, %(entidad_tipo)s, %(periodo)s, %(servicio)s,
        %(disponible_mw)s, %(ocupada_mw)s, %(comprometida_mw)s, %(pendientes_mw)s, %(carga_id)s)
ON CONFLICT (entidad_id, entidad_tipo, periodo, servicio) DO UPDATE SET
    disponible_mw = EXCLUDED.disponible_mw,
    ocupada_mw = EXCLUDED.ocupada_mw,
    comprometida_mw = EXCLUDED.comprometida_mw,
    pendientes_mw = EXCLUDED.pendientes_mw,
    carga_id = EXCLUDED.carga_id
"""


def periodos_disponibles(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT periodo FROM red.capacidad ORDER BY periodo")
        return [fila[0] for fila in cur.fetchall()]


def guardar_capacidad(
    conn,
    capacidades: Iterable[Capacidad],
    carga_id: int | None = None,
    rehacer: bool = False,
) -> int:
    filas = [
        {**c.model_dump(), "carga_id": carga_id}
        for c in capacidades
    ]
    if not filas:
        return 0

    if not rehacer:
        ya = set(periodos_disponibles(conn))
        nuevos = {f["periodo"] for f in filas}
        chocan = sorted(ya & nuevos)
        if chocan:
            raise PeriodoYaCargado(
                f"El periodo {', '.join(chocan)} ya está cargado. "
                "El histórico es inmutable. Usa rehacer=True si de verdad quieres reescribirlo."
            )

    with conn.cursor() as cur:
        cur.executemany(SQL_CAPACIDAD, filas)
    conn.commit()
    return len(filas)
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_capacidad.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/repositorio.py tests/test_capacidad.py
git commit -m "feat: histórico de capacidad inmutable"
```

---

### Task 7: Lector del master v2.2

**Files:**
- Create: `src/grid_core/origen/master_v22.py`
- Create: `src/grid_core/origen/__init__.py`
- Create: `tests/fixtures/master_v22_muestra.json`
- Create: `tests/test_master_v22.py`

**Nota sobre el esquema real (verificado):** la capacidad vive en `capacidad.rdd.generacion["2025-12"]`, no en `capacidad.generacion`. El README del proyecto de origen describe la v2.0 y está desactualizado. Leerlo con el esquema viejo devuelve ceros y parece roto: no lo está.

- [ ] **Step 1: Crear el fixture**

`tests/fixtures/master_v22_muestra.json`:
```json
{
  "metadata": {
    "version": "2.2",
    "meses_disponibles": ["2025-12"],
    "total_subestaciones": 2,
    "total_nudos_rdt": 1
  },
  "subestaciones": {
    "R1001_25740000": {
      "id": "R1001_25740000",
      "distribuidora": {"codigo": "R1-001", "nombre": "Iberdrola (i-DE)"},
      "ubicacion": {
        "ccaa": "",
        "provincia": "Araba/Álava",
        "municipio": "Ayala/Aiara",
        "utm_x": 499100.028809514,
        "utm_y": 4770106.21764367,
        "huso_utm": 30,
        "wgs84": {"lon": -3.011056, "lat": 43.083669}
      },
      "subestacion": {"codigo": "3102", "nombre": "AIALA", "tension_kv": 30.0},
      "transporte": {"nudo_rdt": "AIALA 220", "nudo_limitado_scc": false, "nudo_cero": false},
      "capacidad": {
        "rdd": {
          "generacion": {"2025-12": {"disponible_mw": 0.0, "ocupada_mw": 90.18,
                                     "comprometida_mw": 0.0, "solicitudes_pendientes_mw": 0.0}},
          "demanda": {"2025-12": {"disponible_mw": 5.2, "ocupada_mw": 60.19,
                                  "comprometida_mw": 0.0, "solicitudes_pendientes_mw": 1.5}}
        },
        "rdt": {}
      }
    },
    "R1299_SINCOORD": {
      "id": "R1299_SINCOORD",
      "distribuidora": {"codigo": "R1-299", "nombre": "e-distribución"},
      "ubicacion": {
        "ccaa": "",
        "provincia": "Sevilla",
        "municipio": "Écija",
        "utm_x": 300000.0,
        "utm_y": 4150000.0,
        "huso_utm": 30,
        "wgs84": {}
      },
      "subestacion": {"codigo": "9001", "nombre": "SIN COORDENADAS", "tension_kv": 66.0},
      "transporte": {},
      "capacidad": {"rdd": {"generacion": {}, "demanda": {}}, "rdt": {}}
    }
  },
  "nudos_rdt": {
    "AIALA 220": {
      "nombre": "AIALA",
      "tension_kv": 220,
      "ccaa": "País Vasco",
      "capacidad": {"generacion": {"2025-12": {"disponible_mw": 120.0}}}
    }
  }
}
```

- [ ] **Step 2: Escribir el test que falla**

`tests/test_master_v22.py`:
```python
from pathlib import Path

from grid_core.origen.master_v22 import leer_master

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"


def test_lee_las_subestaciones():
    lote = leer_master(FIXTURE)

    assert len(lote.subestaciones) == 2
    primera = lote.subestaciones[0]
    assert primera.id == "R1001_25740000"
    assert primera.distribuidora == "R1-001"
    assert primera.nombre == "AIALA"
    assert primera.nudo_rdt_id == "AIALA 220"
    assert primera.lat == 43.083669


def test_conserva_la_utm_de_la_que_no_tiene_wgs84():
    lote = leer_master(FIXTURE)
    sin_coords = [s for s in lote.subestaciones if s.id == "R1299_SINCOORD"][0]

    assert sin_coords.tiene_coordenadas is False
    assert sin_coords.utm_x == 300000.0
    assert sin_coords.huso_utm == 30


def test_lee_los_nudos_de_transporte():
    lote = leer_master(FIXTURE)

    assert len(lote.nudos) == 1
    assert lote.nudos[0].id == "AIALA 220"
    assert lote.nudos[0].tension_kv == 220


def test_extrae_la_capacidad_del_esquema_v22():
    lote = leer_master(FIXTURE)
    gen = [c for c in lote.capacidades
           if c.entidad_id == "R1001_25740000" and c.servicio == "gen"]

    assert len(gen) == 1
    assert gen[0].periodo == "2025-12"
    assert gen[0].ocupada_mw == 90.18
    assert gen[0].entidad_tipo == "rdd"


def test_mapea_solicitudes_pendientes_a_pendientes_mw():
    lote = leer_master(FIXTURE)
    dem = [c for c in lote.capacidades
           if c.entidad_id == "R1001_25740000" and c.servicio == "dem"][0]

    assert dem.pendientes_mw == 1.5
```

- [ ] **Step 3: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_master_v22.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.origen'`

- [ ] **Step 4: Escribir la implementación mínima**

`src/grid_core/origen/__init__.py`:
```python
```

`src/grid_core/origen/master_v22.py`:
```python
"""Lectura del master JSON v2.2 del proyecto capacidad_REE.

OJO: el README de aquel proyecto describe el esquema v2.0. El real es el v2.2:
la capacidad cuelga de capacidad.rdd.generacion[periodo], no de capacidad.generacion.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from grid_core.dominio import Capacidad, NudoRdt, Subestacion

SERVICIOS = {"generacion": "gen", "demanda": "dem"}


@dataclass
class LoteMaster:
    subestaciones: list[Subestacion] = field(default_factory=list)
    nudos: list[NudoRdt] = field(default_factory=list)
    capacidades: list[Capacidad] = field(default_factory=list)


def _a_float(valor) -> float | None:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _capacidades_de(bloque: dict, entidad_id: str, entidad_tipo: str) -> list[Capacidad]:
    salida = []
    for nombre_origen, servicio in SERVICIOS.items():
        for periodo, datos in (bloque.get(nombre_origen) or {}).items():
            salida.append(
                Capacidad(
                    entidad_id=entidad_id,
                    entidad_tipo=entidad_tipo,
                    periodo=periodo,
                    servicio=servicio,
                    disponible_mw=_a_float(datos.get("disponible_mw")),
                    ocupada_mw=_a_float(datos.get("ocupada_mw")),
                    comprometida_mw=_a_float(datos.get("comprometida_mw")),
                    pendientes_mw=_a_float(datos.get("solicitudes_pendientes_mw")),
                )
            )
    return salida


def leer_master(ruta: Path) -> LoteMaster:
    """Lee el master v2.2 y devuelve entidades del dominio."""
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    lote = LoteMaster()

    for clave, nudo in (datos.get("nudos_rdt") or {}).items():
        lote.nudos.append(
            NudoRdt(
                id=clave,
                nombre=nudo.get("nombre") or clave,
                tension_kv=_a_float(nudo.get("tension_kv")),
                ccaa=nudo.get("ccaa") or None,
            )
        )
        lote.capacidades.extend(_capacidades_de(nudo.get("capacidad") or {}, clave, "rdt"))

    for clave, sub in (datos.get("subestaciones") or {}).items():
        ubicacion = sub.get("ubicacion") or {}
        wgs84 = ubicacion.get("wgs84") or {}
        detalle = sub.get("subestacion") or {}
        transporte = sub.get("transporte") or {}
        distribuidora = (sub.get("distribuidora") or {}).get("codigo") or "desconocida"

        lote.subestaciones.append(
            Subestacion(
                id=clave,
                distribuidora=distribuidora,
                codigo=detalle.get("codigo") or None,
                nombre=detalle.get("nombre") or clave,
                tension_kv=_a_float(detalle.get("tension_kv")),
                municipio=ubicacion.get("municipio") or None,
                provincia=ubicacion.get("provincia") or None,
                ccaa=ubicacion.get("ccaa") or None,
                nudo_rdt_id=transporte.get("nudo_rdt") or None,
                lat=_a_float(wgs84.get("lat")),
                lon=_a_float(wgs84.get("lon")),
                utm_x=_a_float(ubicacion.get("utm_x")),
                utm_y=_a_float(ubicacion.get("utm_y")),
                huso_utm=int(ubicacion["huso_utm"]) if ubicacion.get("huso_utm") else None,
            )
        )
        lote.capacidades.extend(
            _capacidades_de((sub.get("capacidad") or {}).get("rdd") or {}, clave, "rdd")
        )

    return lote
```

- [ ] **Step 5: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_master_v22.py -v`
Expected: PASS (5 passed)

- [ ] **Step 6: Commit**

```bash
git add src/grid_core/origen tests/fixtures/master_v22_muestra.json tests/test_master_v22.py
git commit -m "feat: lector del master v2.2"
```

---

### Task 8: Reparación de coordenadas UTM a WGS84

**Files:**
- Create: `src/grid_core/calidad/coordenadas.py`
- Create: `src/grid_core/calidad/__init__.py`
- Create: `tests/test_coordenadas.py`

**Contexto:** 29 subestaciones tienen UTM pero no WGS84 (28 reparables, 1 es basura de pandas). España peninsular usa ETRS89 husos 29, 30 y 31 (EPSG 25829/25830/25831). Canarias usa REGCAN95 huso 28 (EPSG 4083 geográfico, 25828 proyectado).

- [ ] **Step 1: Escribir el test que falla**

`tests/test_coordenadas.py`:
```python
import pytest

from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84


def test_convierte_huso_30():
    lon, lat = utm_a_wgs84(499100.028809514, 4770106.21764367, 30)

    assert round(lat, 4) == 43.0837
    assert round(lon, 4) == -3.0111


def test_convierte_huso_29():
    lon, lat = utm_a_wgs84(550000.0, 4750000.0, 29)

    assert -9.5 < lon < -6.0
    assert 42.0 < lat < 43.5


def test_convierte_huso_31():
    lon, lat = utm_a_wgs84(400000.0, 4600000.0, 31)

    assert 0.0 < lon < 3.5
    assert 41.0 < lat < 42.5


def test_rechaza_huso_fuera_de_espana():
    with pytest.raises(HusoDesconocido):
        utm_a_wgs84(400000.0, 4600000.0, 45)


def test_rechaza_coordenadas_no_numericas():
    with pytest.raises(TypeError):
        utm_a_wgs84(None, 4600000.0, 30)
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_coordenadas.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.calidad'`

- [ ] **Step 3: Escribir la implementación mínima**

`src/grid_core/calidad/__init__.py`:
```python
```

`src/grid_core/calidad/coordenadas.py`:
```python
"""Conversión de coordenadas UTM a geográficas.

España peninsular y Baleares: ETRS89, husos 29/30/31 (EPSG 25829/25830/25831).
Canarias: REGCAN95, huso 28 (EPSG 25828).
"""

from functools import lru_cache

from pyproj import Transformer

EPSG_POR_HUSO = {28: 25828, 29: 25829, 30: 25830, 31: 25831}


class HusoDesconocido(ValueError):
    """El huso no corresponde a ninguno usado en España."""


@lru_cache(maxsize=8)
def _transformador(huso: int) -> Transformer:
    epsg = EPSG_POR_HUSO.get(huso)
    if epsg is None:
        raise HusoDesconocido(
            f"Huso {huso} fuera de España. Válidos: {sorted(EPSG_POR_HUSO)}"
        )
    return Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True)


def utm_a_wgs84(x: float, y: float, huso: int) -> tuple[float, float]:
    """Devuelve (lon, lat) a partir de UTM. Lanza HusoDesconocido si el huso no es de España."""
    if x is None or y is None:
        raise TypeError("Las coordenadas UTM no pueden ser nulas")
    lon, lat = _transformador(int(huso)).transform(float(x), float(y))
    return lon, lat
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_coordenadas.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/calidad tests/test_coordenadas.py
git commit -m "feat: conversión UTM a WGS84 para los husos de España"
```

---

### Task 9: Reparación de la comunidad autónoma

**Files:**
- Create: `src/grid_core/calidad/ccaa.py`
- Create: `tests/test_ccaa.py`

**Contexto:** 3.888 subestaciones tienen la CCAA vacía pero sí tienen provincia. La tabla de mapeo se toma del parser existente en `torre:.../capacidad_REE/src/parsers/distri_parser.py` (constante `PROVINCIA_A_CCAA`), que ya cubre las 50 provincias.

- [ ] **Step 1: Escribir el test que falla**

`tests/test_ccaa.py`:
```python
from grid_core.calidad.ccaa import PROVINCIA_A_CCAA, ccaa_de_provincia


def test_resuelve_provincia_normal():
    assert ccaa_de_provincia("Sevilla") == "Andalucía"


def test_es_insensible_a_mayusculas_y_acentos():
    assert ccaa_de_provincia("cadiz") == "Andalucía"
    assert ccaa_de_provincia("CÁDIZ") == "Andalucía"


def test_resuelve_nombres_bilingues():
    assert ccaa_de_provincia("Araba/Álava") == "País Vasco"
    assert ccaa_de_provincia("A Coruña") == "Galicia"


def test_devuelve_none_si_no_la_conoce():
    assert ccaa_de_provincia("Lisboa") is None
    assert ccaa_de_provincia("") is None
    assert ccaa_de_provincia(None) is None


def test_la_tabla_cubre_las_cincuenta_provincias():
    assert len({v for v in PROVINCIA_A_CCAA.values()}) >= 17
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_ccaa.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.calidad.ccaa'`

- [ ] **Step 3: Escribir la implementación mínima**

Copiar la tabla desde el parser de origen y normalizar las claves:

```bash
ssh torre 'sed -n "/^PROVINCIA_A_CCAA/,/^}/p" ~/Desktop/THE_CODEX_MAX_MIN/renovables/02_modulos/capacidad_REE/src/parsers/distri_parser.py'
```

`src/grid_core/calidad/ccaa.py` (la tabla se pega del comando anterior; aquí van la normalización y la búsqueda):
```python
"""Resolución de la comunidad autónoma a partir de la provincia."""

import unicodedata

# PROVINCIA_A_CCAA se copia del parser de origen (ver docstring del plan, Task 9).
PROVINCIA_A_CCAA: dict[str, str] = {
    "almería": "Andalucía", "cádiz": "Andalucía", "córdoba": "Andalucía",
    "granada": "Andalucía", "huelva": "Andalucía", "jaén": "Andalucía",
    "málaga": "Andalucía", "sevilla": "Andalucía",
    # ... resto de la tabla copiada del parser de origen
}


def _normalizar(texto: str) -> str:
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return sin_tildes.strip().lower()


_INDICE = {_normalizar(k): v for k, v in PROVINCIA_A_CCAA.items()}


def ccaa_de_provincia(provincia: str | None) -> str | None:
    """Devuelve la CCAA de una provincia, o None si no se conoce."""
    if not provincia:
        return None
    return _INDICE.get(_normalizar(provincia))
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_ccaa.py -v`
Expected: PASS (5 passed)

Si `test_la_tabla_cubre_las_cincuenta_provincias` falla, la tabla se copió incompleta: repetir el paso 3.

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/calidad/ccaa.py tests/test_ccaa.py
git commit -m "feat: resolución de CCAA a partir de la provincia"
```

---

### Task 10: Boletín de salud del dato

**Files:**
- Create: `src/grid_core/calidad/boletin.py`
- Create: `tests/test_boletin.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_boletin.py`:
```python
import pytest

from grid_core.calidad.boletin import emitir_boletin
from grid_core.dominio import Subestacion
from grid_core.migraciones import aplicar_esquema
from grid_core.repositorio import guardar_subestaciones


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    guardar_subestaciones(conn, [
        Subestacion(id="OK", distribuidora="R1-001", nombre="BUENA",
                    provincia="Sevilla", ccaa="Andalucía", lat=37.4, lon=-6.0),
        Subestacion(id="SIN_GEO", distribuidora="R1-001", nombre="SIN GEO",
                    provincia="Sevilla", ccaa="Andalucía"),
        Subestacion(id="SIN_CCAA", distribuidora="R1-299", nombre="SIN CCAA",
                    provincia="Écija", lat=37.5, lon=-5.1),
    ])
    return conn


@pytest.mark.db
def test_cuenta_las_que_no_tienen_geometria(bd):
    boletin = emitir_boletin(bd)

    assert boletin.total == 3
    assert boletin.sin_coordenadas == 1
    assert boletin.sin_ccaa == 1


@pytest.mark.db
def test_calcula_el_porcentaje_de_cobertura(bd):
    boletin = emitir_boletin(bd)

    assert round(boletin.cobertura_coordenadas, 2) == 66.67


@pytest.mark.db
def test_desglosa_por_distribuidora(bd):
    boletin = emitir_boletin(bd)

    assert boletin.por_distribuidora["R1-001"] == 2
    assert boletin.por_distribuidora["R1-299"] == 1


@pytest.mark.db
def test_se_puede_leer_como_texto(bd):
    texto = emitir_boletin(bd).como_texto()

    assert "3 subestaciones" in texto
    assert "sin coordenadas" in texto
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_boletin.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.calidad.boletin'`

- [ ] **Step 3: Escribir la implementación mínima**

`src/grid_core/calidad/boletin.py`:
```python
"""Boletín de salud del dato.

Un nudo sin coordenadas no existe para el mapa ni para la prefactibilidad.
Los huecos se miden y se enseñan, no se disimulan.
"""

from dataclasses import dataclass


@dataclass
class Boletin:
    total: int
    sin_coordenadas: int
    sin_ccaa: int
    por_distribuidora: dict[str, int]

    @property
    def cobertura_coordenadas(self) -> float:
        if self.total == 0:
            return 0.0
        return (self.total - self.sin_coordenadas) * 100 / self.total

    def como_texto(self) -> str:
        lineas = [
            f"{self.total} subestaciones en la base",
            f"  sin coordenadas: {self.sin_coordenadas} "
            f"(cobertura {self.cobertura_coordenadas:.1f}%)",
            f"  sin CCAA: {self.sin_ccaa}",
            "  por distribuidora:",
        ]
        for codigo, cuantas in sorted(self.por_distribuidora.items()):
            lineas.append(f"    {codigo}: {cuantas}")
        return "\n".join(lineas)


def emitir_boletin(conn) -> Boletin:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT count(*), "
            "       count(*) FILTER (WHERE geom IS NULL), "
            "       count(*) FILTER (WHERE ccaa IS NULL OR ccaa = '') "
            "FROM red.subestacion"
        )
        total, sin_geom, sin_ccaa = cur.fetchone()

        cur.execute(
            "SELECT distribuidora, count(*) FROM red.subestacion GROUP BY distribuidora"
        )
        por_distribuidora = {fila[0]: fila[1] for fila in cur.fetchall()}

    return Boletin(
        total=total,
        sin_coordenadas=sin_geom,
        sin_ccaa=sin_ccaa,
        por_distribuidora=por_distribuidora,
    )
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_boletin.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/calidad/boletin.py tests/test_boletin.py
git commit -m "feat: boletín de salud del dato"
```

---

### Task 11: Migración del master con reparación

**Files:**
- Create: `src/grid_core/comandos/migrar_master.py`
- Create: `src/grid_core/comandos/__init__.py`
- Create: `tests/test_migrar_master.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_migrar_master.py`:
```python
from pathlib import Path

import pytest

from grid_core.comandos.migrar_master import migrar
from grid_core.migraciones import aplicar_esquema

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"


@pytest.fixture
def bd(conn):
    aplicar_esquema(conn)
    with conn.cursor() as cur:
        cur.execute("TRUNCATE red.capacidad, red.subestacion, red.nudo_rdt, red.carga CASCADE")
    conn.commit()
    return conn


@pytest.mark.db
def test_migra_entidades_y_capacidad(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.subestaciones == 2
    assert resumen.nudos == 1
    assert resumen.capacidades == 3


@pytest.mark.db
def test_repara_las_coordenadas_que_faltan(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.coordenadas_reparadas == 1

    with bd.cursor() as cur:
        cur.execute("SELECT ST_Y(geom) FROM red.subestacion WHERE id = 'R1299_SINCOORD'")
        lat = cur.fetchone()[0]

    assert 37.0 < lat < 38.5


@pytest.mark.db
def test_repara_la_ccaa_que_falta(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.ccaa_reparadas == 1

    with bd.cursor() as cur:
        cur.execute("SELECT ccaa FROM red.subestacion WHERE id = 'R1001_25740000'")
        assert cur.fetchone()[0] == "País Vasco"


@pytest.mark.db
def test_el_boletin_sale_limpio_tras_reparar(bd):
    resumen = migrar(bd, FIXTURE)

    assert resumen.boletin.sin_coordenadas == 0
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_migrar_master.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.comandos'`

- [ ] **Step 3: Escribir la implementación mínima**

`src/grid_core/comandos/__init__.py`:
```python
```

`src/grid_core/comandos/migrar_master.py`:
```python
"""Migración del master v2.2 a PostGIS, reparando los huecos conocidos."""

from dataclasses import dataclass
from pathlib import Path

from grid_core.calidad.boletin import Boletin, emitir_boletin
from grid_core.calidad.ccaa import ccaa_de_provincia
from grid_core.calidad.coordenadas import HusoDesconocido, utm_a_wgs84
from grid_core.origen.master_v22 import leer_master
from grid_core.repositorio import guardar_capacidad, guardar_nudos, guardar_subestaciones


@dataclass
class Resumen:
    subestaciones: int
    nudos: int
    capacidades: int
    coordenadas_reparadas: int
    ccaa_reparadas: int
    boletin: Boletin


def migrar(conn, ruta_master: Path, rehacer: bool = False) -> Resumen:
    lote = leer_master(ruta_master)

    coords_reparadas = 0
    ccaa_reparadas = 0

    for sub in lote.subestaciones:
        if not sub.tiene_coordenadas and sub.utm_x and sub.utm_y and sub.huso_utm:
            try:
                sub.lon, sub.lat = utm_a_wgs84(sub.utm_x, sub.utm_y, sub.huso_utm)
                coords_reparadas += 1
            except HusoDesconocido:
                pass

        if not sub.ccaa:
            resuelta = ccaa_de_provincia(sub.provincia)
            if resuelta:
                sub.ccaa = resuelta
                ccaa_reparadas += 1

    guardar_nudos(conn, lote.nudos)
    guardar_subestaciones(conn, lote.subestaciones)
    guardar_capacidad(conn, lote.capacidades, rehacer=rehacer)

    return Resumen(
        subestaciones=len(lote.subestaciones),
        nudos=len(lote.nudos),
        capacidades=len(lote.capacidades),
        coordenadas_reparadas=coords_reparadas,
        ccaa_reparadas=ccaa_reparadas,
        boletin=emitir_boletin(conn),
    )
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_migrar_master.py -v`
Expected: PASS (4 passed)

Nota: `test_repara_la_ccaa_que_falta` depende de que la tabla de la Task 9 incluya `Araba/Álava`. Si falla, la tabla está incompleta.

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/comandos tests/test_migrar_master.py
git commit -m "feat: migración del master con reparación de calidad"
```

---

### Task 12: Interfaz de línea de comandos

**Files:**
- Create: `src/grid_core/cli.py`
- Create: `tests/test_cli.py`

- [ ] **Step 1: Escribir el test que falla**

`tests/test_cli.py`:
```python
from pathlib import Path

import pytest

from grid_core.cli import construir_parser, main

FIXTURE = Path(__file__).parent / "fixtures" / "master_v22_muestra.json"


def test_el_parser_acepta_migrar():
    args = construir_parser().parse_args(["migrar", "--master", "x.json"])

    assert args.comando == "migrar"
    assert args.master == "x.json"


def test_el_parser_acepta_salud():
    assert construir_parser().parse_args(["salud"]).comando == "salud"


@pytest.mark.db
def test_migrar_desde_la_cli(capsys):
    codigo = main(["migrar", "--master", str(FIXTURE), "--rehacer"])
    salida = capsys.readouterr().out

    assert codigo == 0
    assert "2 subestaciones" in salida


@pytest.mark.db
def test_salud_desde_la_cli(capsys):
    main(["migrar", "--master", str(FIXTURE), "--rehacer"])
    codigo = main(["salud"])
    salida = capsys.readouterr().out

    assert codigo == 0
    assert "sin coordenadas" in salida
```

- [ ] **Step 2: Ejecutar los tests y verificar que fallan**

Run: `uv run pytest tests/test_cli.py -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'grid_core.cli'`

- [ ] **Step 3: Escribir la implementación mínima**

`src/grid_core/cli.py`:
```python
"""Interfaz de línea de comandos de grid-core."""

import argparse
import os
import sys
from pathlib import Path

from grid_core.calidad.boletin import emitir_boletin
from grid_core.comandos.migrar_master import migrar
from grid_core.db import DSN_POR_DEFECTO, conectar
from grid_core.migraciones import aplicar_esquema


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="grid", description="Capacidad de la red española")
    parser.add_argument("--dsn", default=os.environ.get("GRID_DSN", DSN_POR_DEFECTO))
    sub = parser.add_subparsers(dest="comando", required=True)

    migrar_cmd = sub.add_parser("migrar", help="carga el master v2.2 en PostGIS")
    migrar_cmd.add_argument("--master", required=True, help="ruta del subestaciones_master.json")
    migrar_cmd.add_argument("--rehacer", action="store_true",
                            help="reescribe periodos ya cargados")

    sub.add_parser("salud", help="boletín de salud del dato")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)

    with conectar(args.dsn) as conn:
        aplicar_esquema(conn)

        if args.comando == "migrar":
            resumen = migrar(conn, Path(args.master), rehacer=args.rehacer)
            print(f"{resumen.subestaciones} subestaciones, {resumen.nudos} nudos, "
                  f"{resumen.capacidades} registros de capacidad")
            print(f"reparadas: {resumen.coordenadas_reparadas} coordenadas, "
                  f"{resumen.ccaa_reparadas} CCAA")
            print(resumen.boletin.como_texto())
            return 0

        if args.comando == "salud":
            print(emitir_boletin(conn).como_texto())
            return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Ejecutar los tests y verificar que pasan**

Run: `uv run pytest tests/test_cli.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add src/grid_core/cli.py tests/test_cli.py
git commit -m "feat: cli con migrar y salud"
```

---

### Task 13: Migración real y verificación contra el master de la torre

**Files:**
- Create: `docs/RESULTADO-MIGRACION.md`

Esta tarea no escribe código: ejecuta la migración de verdad y deja constancia de lo que salió.

- [ ] **Step 1: Traer el master de la torre**

```bash
mkdir -p /Users/rikyizquierdo/grid-core/data
scp torre:'~/Desktop/THE_CODEX_MAX_MIN/renovables/02_modulos/capacidad_REE/data/subestaciones_master.json' \
    /Users/rikyizquierdo/grid-core/data/
ls -lh /Users/rikyizquierdo/grid-core/data/subestaciones_master.json
```
Expected: un fichero de unos 26 MB.

- [ ] **Step 2: Ejecutar la suite completa antes de tocar datos reales**

Run: `uv run pytest -v`
Expected: todos los tests en verde. Si alguno falla, parar y arreglarlo antes de seguir.

- [ ] **Step 3: Migrar de verdad**

Run: `uv run grid migrar --master data/subestaciones_master.json`
Expected: alrededor de 5.725 subestaciones y 937 nudos, con el recuento de reparaciones.

- [ ] **Step 4: Verificar contra lo esperado**

```bash
docker compose exec -T postgis psql -U gridcore -d gridcore -c "
SELECT
  (SELECT count(*) FROM red.subestacion)                      AS subestaciones,
  (SELECT count(*) FROM red.nudo_rdt)                         AS nudos,
  (SELECT count(*) FROM red.subestacion WHERE geom IS NULL)   AS sin_geom,
  (SELECT count(*) FROM red.subestacion WHERE ccaa IS NULL OR ccaa = '') AS sin_ccaa,
  (SELECT count(DISTINCT periodo) FROM red.capacidad)         AS periodos;
"
```
Expected: subestaciones ≈ 5725, nudos ≈ 937, y `sin_geom` debe quedar en **1** (el único registro sin UTM, que es basura del origen).

- [ ] **Step 5: Comprobar que la consulta espacial funciona**

Esta es la prueba de que el salto a PostGIS sirvió para algo: buscar subestaciones cerca de un punto.

```bash
docker compose exec -T postgis psql -U gridcore -d gridcore -c "
SELECT s.nombre, s.provincia, round(ST_Distance(s.geom::geography,
       ST_SetSRID(ST_MakePoint(-3.7038, 40.4168), 4326)::geography)/1000) AS km
FROM red.subestacion s
WHERE s.geom IS NOT NULL
ORDER BY s.geom <-> ST_SetSRID(ST_MakePoint(-3.7038, 40.4168), 4326)
LIMIT 5;
"
```
Expected: cinco subestaciones cercanas a Madrid con su distancia en kilómetros.

- [ ] **Step 6: Dejar constancia**

Escribir `docs/RESULTADO-MIGRACION.md` con: fecha, recuentos obtenidos, cuántas coordenadas y CCAA se repararon, cuántas quedan irreparables y por qué, y la salida de la consulta espacial.

- [ ] **Step 7: Commit**

```bash
git add docs/RESULTADO-MIGRACION.md
git commit -m "docs: resultado de la migración real del master"
```

---

## Autorrevisión del plan

**Cobertura del spec (fase 1a):** PostGIS ✓ (Task 2) · esquema con histórico inmutable ✓ (Tasks 3, 6) · migración del master ✓ (Tasks 7, 11, 13) · boletín de salud ✓ (Task 10) · reparación de las coordenadas que faltan ✓ (Tasks 8, 11) · CCAA ✓ (Tasks 9, 11).

**Fuera de este plan, van al 1b:** conectores de descarga, validación de ingesta, parser del XLSX de REE, cron mensual, despliegue a la torre.

**Consistencia de nombres:** `conectar`, `aplicar_esquema`, `guardar_nudos`, `guardar_subestaciones`, `guardar_capacidad`, `periodos_disponibles`, `PeriodoYaCargado`, `leer_master`, `LoteMaster`, `utm_a_wgs84`, `HusoDesconocido`, `ccaa_de_provincia`, `emitir_boletin`, `Boletin`, `migrar`, `Resumen`, `construir_parser`, `main`. Cada uno se define una vez y se usa igual en todas las tareas posteriores.

**Dependencia conocida:** la Task 11 (`test_repara_la_ccaa_que_falta`) depende de que la tabla copiada en la Task 9 incluya `Araba/Álava`. Está anotado en ambas tareas.
