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

-- El nudo que declara la distribuidora, tal cual viene, sin clave ajena. En el master
-- real 1.127 subestaciones nombran nudos que REE no publica en `nudos_rdt`: si solo
-- guardásemos la clave ajena perderíamos ese dato. Aquí se conserva siempre.
ALTER TABLE red.subestacion ADD COLUMN IF NOT EXISTS nudo_rdt_declarado text;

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

-- Capacidad de los nudos de transporte, con la semántica propia de REE.
-- No se traduce al modelo de las distribuidoras: se perdería el criterio limitante
-- y la capacidad específica de almacenamiento.
CREATE TABLE IF NOT EXISTS red.capacidad_rdt (
    nudo_id            text NOT NULL REFERENCES red.nudo_rdt(id),
    periodo            text NOT NULL,
    servicio           text NOT NULL CHECK (servicio IN ('generacion', 'almacenamiento')),
    margen_mges_mw     numeric,
    margen_mpe_mw      numeric,
    limitante_mges     text,
    limitante_mpe      text,
    otorgada_mw        numeric,
    en_curso_mw        numeric,
    libre_rdt_mges_mw  numeric,
    libre_rdt_mpe_mw   numeric,
    libre_rdd_mges_mw  numeric,
    libre_rdd_mpe_mw   numeric,
    carga_id           bigint REFERENCES red.carga(id),
    PRIMARY KEY (nudo_id, periodo, servicio)
);

-- Márgenes por criterio técnico. Explican POR QUÉ un nudo está limitado.
CREATE TABLE IF NOT EXISTS red.margen_criterio_rdt (
    nudo_id                    text NOT NULL REFERENCES red.nudo_rdt(id),
    periodo                    text NOT NULL,
    wscr_mw                    numeric,
    estatico_generacion_mw     numeric,
    estatico_almacenamiento_mw numeric,
    dinamico_mw                numeric,
    PRIMARY KEY (nudo_id, periodo)
);

CREATE INDEX IF NOT EXISTS ix_capacidad_rdt_margen
    ON red.capacidad_rdt (servicio, margen_mges_mw DESC);

-- Una carga es de un fichero concreto, y los ficheros son de generación O de demanda.
-- Sin distinguirlo, cargar la generación de un mes hacía creer que su demanda ya estaba
-- y al recuperar el histórico la demanda se saltaba entera.
ALTER TABLE red.carga ADD COLUMN IF NOT EXISTS servicio text NOT NULL DEFAULT 'desconocido';
ALTER TABLE red.carga DROP CONSTRAINT IF EXISTS carga_fuente_periodo_sha256_key;
CREATE UNIQUE INDEX IF NOT EXISTS ux_carga_fuente_periodo_servicio_sha
    ON red.carga (fuente, periodo, servicio, sha256);
