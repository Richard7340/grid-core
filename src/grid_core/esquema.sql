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
-- De dónde sale la coordenada del nudo de transporte. REE no publica la posición de sus
-- nudos, así que TODAS las que tenemos son reconstruidas: unas de OpenStreetMap y otras
-- como centro de masas de las subestaciones que cuelgan del nudo. Con `coord_muestras`
-- se distingue el punto de una subestación concreta (1) del promedio de decenas, que no
-- está en ningún sitio real y no sirve para dibujar un anillo de prospección.
ALTER TABLE red.nudo_rdt ADD COLUMN IF NOT EXISTS coord_origen   text;
ALTER TABLE red.nudo_rdt ADD COLUMN IF NOT EXISTS coord_muestras integer;

ALTER TABLE red.subestacion ADD COLUMN IF NOT EXISTS nudo_rdt_declarado text;

-- Procedencia de las entidades, no solo de la capacidad. Una subestacion es la pieza
-- sobre la que se apoya todo lo demas: su coordenada decide donde se dibuja el anillo de
-- prospeccion y su enlace decide de que nudo se lee el margen. Sin saber de que fichero
-- salio, ninguna de las dos cosas se puede contrastar contra el original.
ALTER TABLE red.subestacion ADD COLUMN IF NOT EXISTS carga_id bigint
    REFERENCES red.carga(id);
ALTER TABLE red.nudo_rdt ADD COLUMN IF NOT EXISTS carga_id bigint
    REFERENCES red.carga(id);
-- Las de `zona_rdt` y `margen_criterio_rdt` van mas abajo, junto a su CREATE: aqui esas
-- tablas todavia no existen. Sobre una base ya migrada no se notaba, porque el ALTER
-- encontraba la tabla de una ejecucion anterior, pero el esquema no se podia aplicar de
-- cero. Justo lo que hace falta para levantar la segunda instalacion.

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

ALTER TABLE red.margen_criterio_rdt ADD COLUMN IF NOT EXISTS carga_id bigint
    REFERENCES red.carga(id);

CREATE INDEX IF NOT EXISTS ix_capacidad_rdt_margen
    ON red.capacidad_rdt (servicio, margen_mges_mw DESC);

-- Una carga es de un fichero concreto, y los ficheros son de generación O de demanda.
-- Sin distinguirlo, cargar la generación de un mes hacía creer que su demanda ya estaba
-- y al recuperar el histórico la demanda se saltaba entera.
ALTER TABLE red.carga ADD COLUMN IF NOT EXISTS servicio text NOT NULL DEFAULT 'desconocido';
ALTER TABLE red.carga DROP CONSTRAINT IF EXISTS carga_fuente_periodo_sha256_key;
CREATE UNIQUE INDEX IF NOT EXISTS ux_carga_fuente_periodo_servicio_sha
    ON red.carga (fuente, periodo, servicio, sha256);

-- Capacidad agregada por subestación, con la regla correcta de agregación.
--
-- FUENTE AUTORIZADA: el ANEXO I del propio fichero de UFD (ver
-- docs/fuentes/UFD-anexo-definiciones.md) dice literalmente sobre la capacidad
-- disponible: "La capacidad total disponible en una subestación no es la resultante de
-- sumar la capacidad publicada en los diferentes niveles de tensión". Es decir, NO se
-- suma. Eso lo zanja el gestor de red, no nuestra interpretación.
--
-- De la capacidad OCUPADA el mismo anexo dice que es por posición "incluyendo la
-- generación en las instalaciones aguas abajo", lo que sugeriría que tampoco se suma.
-- PERO al medirlo sobre el dato real esa regla no se sostiene: solo el 47% de las
-- subestaciones de UFD y el 32% de las de e-distribución tienen más ocupada en la
-- tensión alta que en las inferiores. Probablemente "aguas abajo" no se refiera a las
-- otras posiciones de la misma subestación (puede haber transformadores independientes).
-- Como NO está determinado, se publican las dos lecturas y se declara la duda en vez
-- de elegir una y presentarla como verdad.
--
-- Se publican DOS cifras de hueco libre porque la realidad no permite elegir una sola
-- con honestidad:
--   disponible_mw       = el máximo de sus posiciones. Cota INFERIOR, conservadora. Es
--                         la defendible ante un fondo: nunca promete de más.
--   disponible_suma_mw  = la suma de todas. Cota SUPERIOR, optimista. Solo sería cierta
--                         si las posiciones fueran del todo independientes, y sabemos
--                         que en el 89% de los casos comparten límite.
--   disponible_dedup_mw = suma de los valores DISTINTOS. Lectura intermedia y la más
--                         razonable de las tres: si dos posiciones publican exactamente
--                         el mismo número es el mismo hueco (se cuenta una vez), y si
--                         publican números distintos es que cada celda tiene su propio
--                         limitante (se cuentan aparte). Ejemplo real, BESOS: publica
--                         221,89 a 110 kV, 13,18 a 66, 221,89 a 25 y 0 a 11. El máximo
--                         (222) pierde los 13 propios de la celda de 66; la suma (457)
--                         cuenta 221,89 dos veces; deduplicando salen 235.
-- Cuál es la verdad NO se puede determinar solo con este fichero: haría falta el detalle
-- del transformador y del nudo de transporte aguas arriba. Para presentar a un tercero,
-- usar la conservadora y declarar el método.
--
-- Condicionantes de acceso: no dicen cuántos MW hay, dicen si se pueden pedir.
-- REGLA: estos campos CALIFICAN un nudo, nunca lo eliminan. Un parque sin viabilidad
-- física puede desarrollarse entroncando en una línea cercana, y un nudo en concurso
-- tiene capacidad esperando a quien vaya a ese concurso. El sistema informa, el
-- desarrollador decide.
-- Cada fila de un fichero de capacidad es una POSICIÓN dentro de la subestación, no la
-- subestación entera. Dos posiciones pueden estar al mismo nivel de tensión con datos
-- distintos: ALI T3 y ALI T4 son dos transformadores de la misma subestación a 13,2 kV,
-- comparten capacidad disponible y tienen ocupación propia.
--
-- Sin la posición en la clave, la segunda pisaba a la primera con el ON CONFLICT y no
-- quedaba rastro: UFD guardaba 679 de las 8.198 filas que leía de su Excel.
--
-- `posicion` guarda el identificador oficial cuando la distribuidora lo publica (i-DE
-- publica uno único por punto de conexión). Las fuentes que traen una fila por
-- subestación y tensión se quedan con la cadena vacía, y su dato no se mueve.
ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS posicion        text NOT NULL DEFAULT '';
ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS posicion_nombre text;

ALTER TABLE red.capacidad DROP CONSTRAINT IF EXISTS capacidad_pkey;
ALTER TABLE red.capacidad ADD CONSTRAINT capacidad_pkey
    PRIMARY KEY (entidad_id, entidad_tipo, periodo, servicio, posicion);

ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS posiciones_ocupadas integer;
ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS posiciones_libres   integer;
ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS viabilidad_fisica   text;
ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS estado_nudo         text;
ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS nudo_cero           boolean;
ALTER TABLE red.capacidad ADD COLUMN IF NOT EXISTS limitado_scc        boolean;

CREATE INDEX IF NOT EXISTS ix_capacidad_estado ON red.capacidad (estado_nudo)
    WHERE estado_nudo IS NOT NULL;

-- Zonas de capacidad compartida de la red de transporte.
-- REE agrupa nudos en bolsas que comparten capacidad por criterio (estático, dinámico o
-- de cortocircuito). Un nudo puede tener margen propio y estar limitado por su zona: la
-- capacidad EFECTIVA es el mínimo de ambos. Sin esto, el sistema promete lo que no hay.
CREATE TABLE IF NOT EXISTS red.zona_rdt (
    id             text NOT NULL,
    periodo        text NOT NULL,
    criterio       text NOT NULL,
    capacidad_mw   numeric,
    margen_mw      numeric,
    PRIMARY KEY (id, periodo)
);

ALTER TABLE red.zona_rdt ADD COLUMN IF NOT EXISTS carga_id bigint
    REFERENCES red.carga(id);

CREATE TABLE IF NOT EXISTS red.nudo_zona (
    nudo_id   text NOT NULL,
    zona_id   text NOT NULL,
    periodo   text NOT NULL,
    PRIMARY KEY (nudo_id, zona_id, periodo)
);

CREATE INDEX IF NOT EXISTS ix_nudo_zona_zona ON red.nudo_zona (zona_id, periodo);

-- Para evaluar UNA posición concreta, usar red.capacidad, que es el dato fino y exacto.
-- Se recrea entera: CREATE OR REPLACE no admite reordenar ni insertar columnas.
DROP VIEW IF EXISTS red.v_capacidad_subestacion;
CREATE VIEW red.v_capacidad_subestacion AS
SELECT
    s.distribuidora,
    s.codigo,
    min(s.nombre)                    AS nombre,
    min(s.provincia)                 AS provincia,
    min(s.ccaa)                      AS ccaa,
    c.periodo,
    c.servicio,
    count(*)                         AS posiciones,
    max(s.tension_kv)                AS tension_max_kv,
    max(c.disponible_mw)             AS disponible_mw,
    sum(c.disponible_mw)             AS disponible_suma_mw,
    sum(DISTINCT c.disponible_mw)    AS disponible_dedup_mw,
    sum(c.ocupada_mw)                AS ocupada_suma_mw,
    max(c.ocupada_mw)                AS ocupada_max_mw,
    max(c.pendientes_mw)             AS pendientes_mw,
    min(s.geom::text)::geometry      AS geom
FROM red.capacidad c
JOIN red.subestacion s ON s.id = c.entidad_id
WHERE c.entidad_tipo = 'rdd' AND s.codigo IS NOT NULL
GROUP BY s.distribuidora, s.codigo, c.periodo, c.servicio;

-- Capacidad EFECTIVA de un nudo de transporte: el mínimo entre su margen propio y el
-- margen que le queda a la bolsa de capacidad compartida a la que pertenece.
--
-- Un nudo puede publicar 500 MW de margen y estar en una zona a la que solo le quedan
-- 200: lo que de verdad se puede solicitar son 200. Contar el valor nodal sin mirar la
-- zona promete capacidad que no existe.
DROP VIEW IF EXISTS red.v_capacidad_efectiva_rdt;
CREATE VIEW red.v_capacidad_efectiva_rdt AS
SELECT
    c.nudo_id,
    n.nombre,
    n.ccaa,
    n.tension_kv,
    c.periodo,
    c.servicio,
    c.margen_mges_mw                        AS margen_nodal_mges_mw,
    c.margen_mpe_mw                         AS margen_nodal_mpe_mw,
    min(z.margen_mw)                        AS margen_zonal_mw,
    least(c.margen_mpe_mw, coalesce(min(z.margen_mw), c.margen_mpe_mw))  AS efectiva_mpe_mw,
    least(c.margen_mges_mw, coalesce(min(z.margen_mw), c.margen_mges_mw)) AS efectiva_mges_mw,
    count(z.id)                             AS zonas,
    c.limitante_mpe
FROM red.capacidad_rdt c
JOIN red.nudo_rdt n ON n.id = c.nudo_id
LEFT JOIN red.nudo_zona nz ON nz.nudo_id = c.nudo_id AND nz.periodo = c.periodo
LEFT JOIN red.zona_rdt z ON z.id = nz.zona_id AND z.periodo = nz.periodo
GROUP BY c.nudo_id, n.nombre, n.ccaa, n.tension_kv, c.periodo, c.servicio,
         c.margen_mges_mw, c.margen_mpe_mw, c.limitante_mpe;

-- ─────────────────────────────────────────────────────────────────────────────
-- El catálogo de capas oficiales, para que lo consulten el mapa y el agente.
--
-- La fuente que manda es config/capas.json, que se versiona en git y se lee a mano.
-- Esto es su copia consultable: se sincroniza, no se edita.
--
-- Se guarda ENTERO, incluidos los servicios caídos y las capas que no tienen fuente
-- pública (gasoductos, servidumbres aeronáuticas). Lo que no consta aquí acabaría
-- dándose por consultado, y "sin afección" sobre algo que nunca se miró es la mentira
-- más cara que puede contar una prefactibilidad.
CREATE SCHEMA IF NOT EXISTS capas;

CREATE TABLE IF NOT EXISTS capas.servicio (
    id                text PRIMARY KEY,
    organismo         text NOT NULL,
    ambito            text NOT NULL,   -- 'nacional' o el nombre de la comunidad
    tema              text NOT NULL,
    severidad         text NOT NULL,
    url               text NOT NULL,
    protocolo         text NOT NULL,
    fuente_documental text NOT NULL DEFAULT '',
    estado            text NOT NULL DEFAULT 'sin_sondear',
    version           text NOT NULL DEFAULT '',
    titulo            text NOT NULL DEFAULT '',
    detalle           text NOT NULL DEFAULT '',
    verificado_en     timestamptz
);

CREATE TABLE IF NOT EXISTS capas.capa (
    servicio_id text NOT NULL REFERENCES capas.servicio(id) ON DELETE CASCADE,
    nombre      text NOT NULL,
    titulo      text NOT NULL DEFAULT '',
    temas       text[] NOT NULL DEFAULT '{}',
    PRIMARY KEY (servicio_id, nombre)
);

CREATE INDEX IF NOT EXISTS ix_capa_temas ON capas.capa USING gin (temas);
CREATE INDEX IF NOT EXISTS ix_servicio_ambito ON capas.servicio (ambito, estado);

-- El canal por el que ese servicio sirve GEOMETRIA, que casi nunca es su URL de WMS.
-- Un WMS devuelve imagenes: con un PNG no se puede calcular que parte de un anillo cae
-- en zona protegida. 102 de los 116 servicios del catalogo son WMS, asi que sin esto el
-- cruce de capas se queda a medias por diseno. `vectorial_estado` guarda tambien los
-- «no tiene», porque un hueco que no consta se vuelve a sondear cada vez y, peor, nadie
-- sabe que esa capa no se puede cruzar hasta el dia en que hace falta cruzarla.
ALTER TABLE capas.servicio ADD COLUMN IF NOT EXISTS url_vectorial         text;
ALTER TABLE capas.servicio ADD COLUMN IF NOT EXISTS protocolo_vectorial   text;
ALTER TABLE capas.servicio ADD COLUMN IF NOT EXISTS vectorial_estado      text
    NOT NULL DEFAULT 'sin_sondear';
ALTER TABLE capas.servicio ADD COLUMN IF NOT EXISTS vectorial_detalle     text;
ALTER TABLE capas.servicio ADD COLUMN IF NOT EXISTS vectorial_sondeado_en timestamp with time zone;

-- Las capas que sirve el canal VECTORIAL, que no son las del WMS. Un servicio puede
-- publicar doscientas capas por WMS y solo veinte por WFS, y son esas veinte las unicas
-- que se pueden descargar o intersecar.
--
-- `ref` es lo que de verdad se le manda al servidor: el typename en un WFS
-- («urb:clasificacion_suelo») o el indice numerico de la capa en un ArcGIS, porque la
-- consulta va a `/MapServer/{id}/query`. Sin esa referencia el canal esta localizado
-- pero no se puede usar.
CREATE TABLE IF NOT EXISTS capas.capa_vectorial (
    servicio_id text   NOT NULL REFERENCES capas.servicio(id) ON DELETE CASCADE,
    ref         text   NOT NULL,
    titulo      text   NOT NULL DEFAULT '',
    temas       text[] NOT NULL DEFAULT '{}',
    PRIMARY KEY (servicio_id, ref)
);

CREATE INDEX IF NOT EXISTS ix_capa_vectorial_temas
    ON capas.capa_vectorial USING gin (temas);

-- Geometrías de las capas oficiales, traídas a casa.
--
-- Preguntar a los servidores públicos punto por punto no escala: 7.607 subestaciones por
-- una docena de capas son decenas de miles de peticiones, lentas y a merced de que el
-- servicio esté levantado. Con la geometría aquí, el cruce es una consulta espacial local
-- y además da la DISTANCIA a la afección, no solo si toca o no. Y la distancia es lo que
-- separa "inviable" de "cuesta 200.000 euros más de línea".
--
-- No sustituye a la consulta en vivo: para emitir un informe se confirma contra la fuente
-- oficial en ese momento. Esto es para cribar, aquello para afirmar.
CREATE TABLE IF NOT EXISTS capas.geometria (
    servicio_id  text NOT NULL REFERENCES capas.servicio(id) ON DELETE CASCADE,
    capa         text NOT NULL,
    gid          text NOT NULL,      -- el identificador que da la propia administración
    nombre       text,
    propiedades  jsonb NOT NULL DEFAULT '{}'::jsonb,
    geom         geometry(MultiPolygon, 4326),
    descargado_en timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (servicio_id, capa, gid)
);

CREATE INDEX IF NOT EXISTS ix_geometria_geom ON capas.geometria USING gist (geom);
CREATE INDEX IF NOT EXISTS ix_geometria_capa ON capas.geometria (servicio_id, capa);

-- ─────────────────────────────────────────────────────────────────────────────
-- Costes: equipos, BOS y terreno.
--
-- NACE VACÍO A PROPÓSITO. Aquí no hay ni una cifra puesta por el sistema: los precios
-- vienen de proveedores reales y de la experiencia de quien desarrolla. Un número
-- plausible metido de oficio acabaría en un modelo financiero como si fuera un dato, y
-- un fondo no puede recibir eso.
--
-- Todo precio lleva SU FUENTE y SU FECHA. Sin ellas no entra: un precio de equipo sin
-- fecha es inservible a los seis meses, y sin proveedor no se puede volver a pedir.
CREATE SCHEMA IF NOT EXISTS costes;

CREATE TABLE IF NOT EXISTS costes.proveedor (
    id          text PRIMARY KEY,
    nombre      text NOT NULL,
    tipo        text NOT NULL,   -- fabricante | epc | distribuidor | ingenieria
    tecnologias text[] NOT NULL DEFAULT '{}',
    contacto    text,
    notas       text,
    alta_en     timestamptz NOT NULL DEFAULT now()
);

-- Precio de un concepto para una tecnología, con su unidad y su vigencia.
CREATE TABLE IF NOT EXISTS costes.precio (
    id            bigserial PRIMARY KEY,
    tecnologia    text NOT NULL,        -- FV | EOL | BESS | DC | H2
    concepto      text NOT NULL,        -- modulos | inversor | bateria | bos | obra_civil...
    unidad        text NOT NULL,        -- EUR/MW | EUR/MWh | EUR/km | EUR/ud
    importe       numeric NOT NULL,
    moneda        text NOT NULL DEFAULT 'EUR',
    -- El precio depende del tamaño y de la tensión: no cuesta lo mismo el MW de una
    -- planta de 5 MW que el de una de 200, ni conectar en 20 kV que en 220.
    potencia_min_mw numeric,
    potencia_max_mw numeric,
    tension_kv      numeric,
    proveedor_id  text REFERENCES costes.proveedor(id),
    fuente        text NOT NULL,        -- oferta, factura, base de datos, estimación propia
    fecha         date NOT NULL,
    fiabilidad    text NOT NULL DEFAULT 'estimacion'
                  CHECK (fiabilidad IN ('oferta_firme', 'oferta_indicativa',
                                        'historico_propio', 'estimacion')),
    notas         text
);

CREATE INDEX IF NOT EXISTS ix_precio_busqueda
    ON costes.precio (tecnologia, concepto, fecha DESC);

-- Precio del suelo por zona. Igual: solo entra dato de origen conocido. NADA de scraping
-- de portales inmobiliarios; catastro como base y ofertas que los proveedores aporten.
CREATE TABLE IF NOT EXISTS costes.suelo (
    id          bigserial PRIMARY KEY,
    provincia   text NOT NULL,
    municipio   text,
    uso         text,                   -- rustico | industrial | urbanizable
    regimen     text NOT NULL CHECK (regimen IN ('compra', 'arrendamiento')),
    importe     numeric NOT NULL,
    unidad      text NOT NULL,          -- EUR/ha | EUR/ha/anio | EUR/m2
    fuente      text NOT NULL,
    fecha       date NOT NULL,
    geom        geometry(Point, 4326),
    notas       text
);

CREATE INDEX IF NOT EXISTS ix_suelo_zona ON costes.suelo (provincia, municipio, regimen);
CREATE INDEX IF NOT EXISTS ix_suelo_geom ON costes.suelo USING gist (geom);

-- ─────────────────────────────────────────────────────────────────────────────
-- Precios del mercado diario. Se guarda el dato REAL publicado por OMIE, sin tocar.
--
-- La proyección a los años de vida útil de un proyecto se calcula a partir de aquí y se
-- guarda aparte (mercado.curva), porque son cosas distintas: esto es un hecho y aquello
-- es una hipótesis nuestra. Mezclarlas sería vender una opinión como si fuera un dato.
CREATE SCHEMA IF NOT EXISTS mercado;

CREATE TABLE IF NOT EXISTS mercado.precio_diario (
    fecha            date    NOT NULL,
    periodo          integer NOT NULL CHECK (periodo BETWEEN 1 AND 96),
    espana_eur_mwh   numeric NOT NULL,
    portugal_eur_mwh numeric,
    descargado_en    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (fecha, periodo)
);

CREATE INDEX IF NOT EXISTS ix_precio_fecha ON mercado.precio_diario (fecha);

-- ─────────────────────────────────────────────────────────────────────────────
-- Proyectos que las comunidades publican en sus boletines oficiales.
--
-- Cada comunidad publica proyecto a proyecto cuando alcanza una fase (información
-- pública, autorización previa, DIA...). Nadie junta eso. Reunido, contesta preguntas que
-- hoy solo se responden por intuición: cuánto tarda de verdad una fotovoltaica en Aragón,
-- si Extremadura ya está saturada de solar, qué comunidad resuelve más rápido.
--
-- Y sirve al motor: un nudo en una comunidad con cien proyectos en cola no es la misma
-- oportunidad que uno donde no hay nadie.
CREATE SCHEMA IF NOT EXISTS tramitacion;

CREATE TABLE IF NOT EXISTS tramitacion.proyecto_publicado (
    id             bigserial PRIMARY KEY,
    comunidad      text NOT NULL,
    provincia      text,
    municipio      text,
    promotor       text,
    denominacion   text NOT NULL,
    tecnologia     text,              -- FV | EOL | BESS | DC | H2 | otra
    potencia_mw    numeric,
    fase           text NOT NULL,     -- informacion_publica | aap | dia | construccion | servicio
    fecha_publicacion date NOT NULL,
    -- Trazabilidad: de qué boletín salió y dónde verlo.
    boletin        text NOT NULL,
    referencia     text,
    url            text,
    nudo_declarado text,              -- la subestación de conexión, si el anuncio la dice
    geom           geometry(Point, 4326),
    cargado_en     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (boletin, referencia, fase)
);

CREATE INDEX IF NOT EXISTS ix_proyecto_comunidad ON tramitacion.proyecto_publicado (comunidad, tecnologia);
CREATE INDEX IF NOT EXISTS ix_proyecto_fecha ON tramitacion.proyecto_publicado (fecha_publicacion);
CREATE INDEX IF NOT EXISTS ix_proyecto_geom ON tramitacion.proyecto_publicado USING gist (geom);


-- ---------------------------------------------------------------------------
-- La legislación de las diecisiete comunidades, consultable
-- ---------------------------------------------------------------------------
--
-- Hoy, para saber qué le piden a una fotovoltaica de 12 MW en Soria hay que leer un
-- decreto autonómico, una ley ambiental y un reglamento de suelo. Eso es lo que separa a
-- quien puede desarrollar de quien no, y no es una barrera técnica: es una barrera de
-- acceso a información que ya es pública.
--
-- Estas tablas la ponen en un sitio. Con dos cuidados que gobiernan todo el diseño:
--
--   1. NADA sin fundamento. Cada plazo, cada umbral y cada entregable arrastra su norma y
--      su artículo. Un dato que no se puede comprobar no sirve para planificar.
--   2. Se guarda lo que NO vale. Una norma derogada o anulada por el Constitucional sigue
--      circulando por informes y webs; tenerla marcada evita citarla como derecho vivo.

CREATE TABLE IF NOT EXISTS tramitacion.norma (
    id             bigserial PRIMARY KEY,
    comunidad      text NOT NULL,
    titulo         text NOT NULL,
    boletin        text NOT NULL,
    url            text NOT NULL,
    objeto         text,
    -- Hasta dónde se comprobó: texto_boletin | ficha_oficial | fuente_secundaria.
    verificacion   text NOT NULL,
    -- vigente | derogada | anulada. 'anulada' es la lista negra: el Decreto-ley 1/2023 de
    -- Aragón lo tumbó el Constitucional (STC 113/2024) y aún se cita como aplicable.
    estado         text NOT NULL DEFAULT 'vigente',
    motivo_estado  text,              -- qué norma o sentencia la tumbó
    verificado_en  date,
    UNIQUE (comunidad, titulo)
);

-- Los umbrales que deciden qué régimen le toca a un proyecto según lo que ES.
-- En Castilla y León la solar cambia de régimen a los 10 MW; en Castilla-La Mancha, a las
-- 100 hectáreas. La misma pregunta medida en magnitudes distintas.
CREATE TABLE IF NOT EXISTS tramitacion.regla (
    id                bigserial PRIMARY KEY,
    comunidad         text NOT NULL,
    consecuencia      text NOT NULL,   -- eia_ordinaria | eia_simplificada | procedimiento_autonomico | competencia_estatal
    tecnologia        text,            -- NULL = alcanza a todas
    potencia_min_mw   numeric,
    potencia_max_mw   numeric,
    superficie_min_ha numeric,
    superficie_max_ha numeric,
    norma_id          bigint NOT NULL REFERENCES tramitacion.norma(id),
    articulo          text NOT NULL
);

-- Las paradas del procedimiento, en orden, con el plazo que la ley da a la administración.
CREATE TABLE IF NOT EXISTS tramitacion.hito (
    id                 bigserial PRIMARY KEY,
    comunidad          text NOT NULL,
    nombre             text NOT NULL,
    orden              int NOT NULL,
    plazo_legal_meses  int,
    silencio           text,           -- desestimatorio | estimatorio
    norma_id           bigint NOT NULL REFERENCES tramitacion.norma(id),
    articulo           text NOT NULL,
    -- Un hito puede existir solo para cierta tecnología o tamaño (vía simplificada, etc.)
    aplica_a           text,
    UNIQUE (comunidad, nombre)
);

CREATE TABLE IF NOT EXISTS tramitacion.entregable (
    id           bigserial PRIMARY KEY,
    hito_id      bigint NOT NULL REFERENCES tramitacion.hito(id) ON DELETE CASCADE,
    nombre       text NOT NULL,
    descripcion  text NOT NULL,
    obligatorio  boolean NOT NULL DEFAULT true,
    articulo     text
);

-- Lo que puede tumbar un proyecto antes de empezar, y lo que cuesta dinero.
-- Castilla y León inadmite una fotovoltaica a menos de 500 m de núcleo urbano: eso no es
-- un condicionado que se negocia, es una puerta cerrada. Y el canon del 2% de Extremadura
-- son cientos de miles de euros que casi nunca están en el modelo financiero.
CREATE TABLE IF NOT EXISTS tramitacion.condicion (
    id           bigserial PRIMARY KEY,
    comunidad    text NOT NULL,
    tipo         text NOT NULL,    -- ubicacion | economica | societaria | suelo
    descripcion  text NOT NULL,
    tecnologia   text,
    valor        numeric,          -- metros, porcentaje, hectáreas
    unidad       text,
    bloqueante   boolean NOT NULL DEFAULT false,
    norma_id     bigint NOT NULL REFERENCES tramitacion.norma(id),
    articulo     text NOT NULL,
    -- Las vías rápidas caducan: la de Castilla-La Mancha cerró el 31/12/2024.
    vigente_hasta date
);

CREATE INDEX IF NOT EXISTS ix_norma_comunidad ON tramitacion.norma (comunidad, estado);
CREATE INDEX IF NOT EXISTS ix_regla_comunidad ON tramitacion.regla (comunidad, tecnologia);
CREATE INDEX IF NOT EXISTS ix_hito_comunidad ON tramitacion.hito (comunidad, orden);
CREATE INDEX IF NOT EXISTS ix_condicion_comunidad ON tramitacion.condicion (comunidad, tipo);

-- El boletín también se equivoca: se vio «una instalación de almacenamiento de 20.367 MW»,
-- que en español son veinte mil megavatios de baterías. Se guarda la cifra literal para
-- poder auditarla contra la fuente, pero marcada, y los agregados la excluyen: no se sabe
-- qué lectura quiso decir el anuncio y elegir una sería inventarla.
ALTER TABLE tramitacion.proyecto_publicado
    ADD COLUMN IF NOT EXISTS potencia_dudosa boolean NOT NULL DEFAULT false;

-- ---------------------------------------------------------------------------
-- Códigos de red: lo que la red exige por el tamaño que tiene el proyecto
-- ---------------------------------------------------------------------------
-- Son los costes que aparecen tarde. Se guardan en la base para poder cruzarlos con los
-- nudos: la categoría depende de la tensión del punto de conexión, así que la misma
-- potencia en dos nudos distintos puede caer en categorías distintas.
CREATE SCHEMA IF NOT EXISTS codigos_red;

-- Los umbrales que deciden la letra. Península y territorios no peninsulares tienen
-- tablas distintas, y la insular es mucho más estricta: tipo C empieza en 1 MW, no en 5.
CREATE TABLE IF NOT EXISTS codigos_red.umbral (
    id            bigserial PRIMARY KEY,
    ambito        text NOT NULL,    -- peninsular | no_peninsular
    categoria     text NOT NULL,    -- A | B | C | D
    pmax_min_mw   numeric,
    pmax_max_mw   numeric,          -- NULL en la categoría D: no tiene techo
    tension_d_kv  numeric NOT NULL, -- a partir de aquí es tipo D sin mirar la potencia
    norma         text NOT NULL,
    articulo      text NOT NULL,
    UNIQUE (ambito, categoria)
);

-- Qué se le exige a cada categoría, y si eso implica comprar algo o solo ajustarlo.
-- La diferencia importa: reajustar una protección no cuesta lo que compensar reactiva.
CREATE TABLE IF NOT EXISTS codigos_red.requisito (
    id          bigserial PRIMARY KEY,
    nombre      text NOT NULL UNIQUE,
    categorias  text[] NOT NULL,
    que_exige   text NOT NULL,
    capex       boolean NOT NULL DEFAULT false,
    norma       text NOT NULL,
    articulo    text NOT NULL,
    -- Los requisitos entran con fecha: el tipo A no soportaba huecos de tensión hasta
    -- que la Orden TED/82/2026 se lo exigió desde el 12/05/2026.
    desde       date
);

-- Los saltos de coste que NO cambian la letra. El de la reactiva está en 15 MW y el del
-- centro de control en 5 MW: ninguno es frontera de categoría, y los dos mueven el
-- presupuesto. Son el sitio donde un proyecto se encarece sin que nada lo anuncie.
CREATE TABLE IF NOT EXISTS codigos_red.escalon (
    id                       bigserial PRIMARY KEY,
    nombre                   text NOT NULL UNIQUE,
    umbral_mw                numeric NOT NULL,
    umbral_mw_no_peninsular  numeric,
    que_cambia               text NOT NULL,
    por_que_importa          text NOT NULL,
    norma                    text NOT NULL,
    articulo                 text NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_requisito_capex ON codigos_red.requisito (capex);

-- ---------------------------------------------------------------------------
-- Autoconsumo y comunidades energéticas
-- ---------------------------------------------------------------------------
-- Se guardan en la base para poder cruzarlos con la geografía: el radio de proximidad se
-- traza desde un punto, y la definición de zona de reto demográfico se resuelve contra el
-- padrón. Con esto en SQL, el mapa puede pintar dónde alcanza cada criterio.
CREATE SCHEMA IF NOT EXISTS autoconsumo;

-- Por qué vías puede una instalación considerarse próxima a un consumo. La que más alcance
-- da NO es de distancia: compartir centro de transformación no tiene límite de metros ni
-- de potencia, y es la que casi nadie explota.
CREATE TABLE IF NOT EXISTS autoconsumo.criterio_proximidad (
    clave            text PRIMARY KEY,
    titulo           text NOT NULL,
    distancia_max_m  integer,          -- NULL: no es un criterio de distancia
    potencia_max_mw  numeric,          -- NULL: sin tope de potencia
    tecnologias      text[] NOT NULL DEFAULT '{}',  -- vacío: el precepto no distingue
    tipo             text NOT NULL,    -- red_interior | a_traves_de_la_red
    norma            text NOT NULL,
    articulo         text NOT NULL,
    vigente_desde    date NOT NULL,
    nota             text
);

-- Lo que decide el régimen económico es la potencia, no la distancia. El corte está en
-- 100 kW: por debajo hay compensación simplificada y no hay que depositar aval.
CREATE TABLE IF NOT EXISTS autoconsumo.regimen (
    clave                     text PRIMARY KEY,
    potencia_max_kw           numeric,   -- NULL en el tramo sin techo
    compensacion_simplificada boolean NOT NULL,
    garantia_40_eur_kw        boolean NOT NULL,
    autorizacion_administrativa boolean NOT NULL,
    inscripcion_raipree       boolean NOT NULL,
    norma                     text NOT NULL,
    nota                      text
);

-- Las dos figuras de comunidad energética. La que más se anuncia es la que peor está
-- regulada: la ciudadana remite a un reglamento que a día de hoy no existe.
CREATE TABLE IF NOT EXISTS autoconsumo.figura_comunitaria (
    clave              text PRIMARY KEY,   -- CER | CCE
    nombre             text NOT NULL,
    operativa          boolean NOT NULL,
    exige_proximidad   boolean NOT NULL,
    proximidad_km      integer,
    solo_renovables    boolean NOT NULL,
    quien_puede_ser_socio text NOT NULL,
    norma              text NOT NULL,
    nota               text
);

-- Qué aporta cada comunidad autónoma. Solo cuatro tienen norma propia localizada, y no
-- haberla encontrado en las demás no prueba que no exista.
CREATE TABLE IF NOT EXISTS autoconsumo.normativa_comunitaria (
    comunidad            text PRIMARY KEY,
    norma                text NOT NULL,
    regimen_completo     boolean NOT NULL DEFAULT false,
    suelo_publico        text,      -- directo | reservable | concurso_reservado
    poligono_industrial  boolean NOT NULL DEFAULT false,
    que_aporta           text NOT NULL,
    aviso                text
);

-- ---------------------------------------------------------------------------
-- Suelo: la facultad de expropiar
-- ---------------------------------------------------------------------------
-- Decide si el suelo es una variable negociable con palanca detrás o una condición previa.
CREATE SCHEMA IF NOT EXISTS suelo;

CREATE TABLE IF NOT EXISTS suelo.facultad_expropiar (
    tecnologia text PRIMARY KEY,
    -- NULL a propósito: hay tecnologías cuya facultad la ley NO resuelve, y elegir una
    -- respuesta sería inventar. El híbrido de baterías es exactamente ese caso.
    puede      boolean,
    norma      text NOT NULL,
    articulo   text NOT NULL,
    nota       text
);

-- Desde marzo de 2026 la expropiación dejó de ser la primera carta: hay que acreditar
-- acuerdos previos. Y el umbral autonómico manda sobre el estatal cuando existe.
CREATE TABLE IF NOT EXISTS suelo.umbral_acuerdo_previo (
    id              bigserial PRIMARY KEY,
    comunidad       text,        -- NULL: umbral estatal
    pct_superficie  numeric NOT NULL,
    -- Castilla y León mide además FINCAS, y eso es más duro aunque el porcentaje coincida:
    -- un propietario con muchas parcelas pequeñas bloquea sin tener la superficie.
    pct_fincas      numeric,
    tecnologias     text[] NOT NULL,
    norma           text NOT NULL,
    articulo        text NOT NULL,
    nota            text
);

CREATE INDEX IF NOT EXISTS ix_umbral_comunidad ON suelo.umbral_acuerdo_previo (comunidad);

-- ---------------------------------------------------------------------------
-- Catastro: los edificios que dan la superficie implantable
-- ---------------------------------------------------------------------------
-- La capa que faltaba para que el motor discrimine de verdad. De una sola descarga salen
-- dos cosas: agrupando huellas de uso industrial se obtienen los polígonos empresariales,
-- y el área de esas mismas huellas es la cubierta aprovechable.
CREATE SCHEMA IF NOT EXISTS catastro;

CREATE TABLE IF NOT EXISTS catastro.edificio (
    referencia     text PRIMARY KEY,
    municipio      text NOT NULL,   -- código INE de 5 dígitos
    uso            text,            -- 3_industrial, 1_residential, 2_agriculture...
    -- La superficie CONSTRUIDA que declara Catastro. NULL cuando no la publica: cero
    -- significaría «no tiene», y son cosas distintas.
    construida_m2  numeric,
    -- El área del POLÍGONO, que es lo que ve el sol. Se calcula al insertar, en geografía,
    -- para no depender de la proyección de origen. Confundirla con la construida duplica
    -- la potencia instalable de cualquier nave de dos plantas.
    cubierta_m2    numeric NOT NULL,
    -- Se guarda en 4326 como todo lo demás del sistema, aunque Catastro publique en 25830:
    -- tener la mitad de las capas en un sistema y la otra mitad en otro es la receta para
    -- un cruce espacial silenciosamente equivocado.
    -- MultiPolygon, no Polygon: un edificio de Catastro puede venir partido en varios
    -- cuerpos (medido: hasta 42 en una sola referencia). Declararlo Polygon obligaba a
    -- quedarse con uno y tirar el resto, y así se perdía hasta el 48% de una nave real.
    geom           geometry(MultiPolygon, 4326) NOT NULL,
    cargado_en     timestamptz NOT NULL DEFAULT now()
);

-- Las bases que se crearon cuando la columna era `Polygon` se migran aquí. Va dentro de
-- un IF porque el ALTER reescribe la tabla entera, y sobre el millón de edificios ya
-- cargados eso son minutos: aplicarlo en cada arranque del esquema sería un peaje inútil.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM geometry_columns
        WHERE f_table_schema = 'catastro' AND f_table_name = 'edificio' AND type = 'POLYGON'
    ) THEN
        ALTER TABLE catastro.edificio
            ALTER COLUMN geom TYPE geometry(MultiPolygon, 4326) USING ST_Multi(geom);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_edificio_geom ON catastro.edificio USING gist (geom);
CREATE INDEX IF NOT EXISTS ix_edificio_uso ON catastro.edificio (uso, municipio);

-- El solape con zonas protegidas se PRECALCULA. Hacerlo al vuelo con ST_Union por cada
-- edificio tardaba 6 minutos en una sola provincia, lo que serían más de 5 horas en toda
-- España y hace inviable cualquier consulta interactiva.
ALTER TABLE catastro.edificio
    ADD COLUMN IF NOT EXISTS restringida_m2 numeric,
    -- Contra cuántas capas se calculó. Si luego se descargan más, este número delata que
    -- el cálculo está viejo: sin él, un dato obsoleto sería indistinguible de uno fresco.
    ADD COLUMN IF NOT EXISTS capas_al_calcular integer,
    ADD COLUMN IF NOT EXISTS restriccion_calculada_en timestamptz;

CREATE INDEX IF NOT EXISTS ix_edificio_restriccion
    ON catastro.edificio (municipio, uso) WHERE restringida_m2 IS NOT NULL;

-- La superficie restringida no puede superar a la cubierta: una intersección nunca es
-- mayor que la geometría que la contiene. El código ya lo capa con least(), pero durante
-- una carga larga se detectó una fila inconsistente, así que la garantía sube al nivel de
-- los datos: aquí es imposible por construcción, no por confianza en quien escribe.
-- El margen de 1 m² absorbe la diferencia entre calcular el área con la fórmula de Gauss
-- sobre coordenadas métricas y hacerlo en geografía, que difieren en torno al 0,04%.
ALTER TABLE catastro.edificio
    DROP CONSTRAINT IF EXISTS restringida_no_supera_cubierta;
ALTER TABLE catastro.edificio
    ADD CONSTRAINT restringida_no_supera_cubierta
    CHECK (restringida_m2 IS NULL OR restringida_m2 <= cubierta_m2 + 1);

-- El índice sobre `geom` NO sirve cuando la consulta hace ST_DWithin(geom::geography, ...):
-- el cast convierte la expresión en otra cosa y el planificador se va a escaneo completo.
-- Con 700.000 edificios eso son consultas de media hora, y así se saturó la base entera
-- durante la carga: nueve peticiones idénticas apiladas, cada una escaneando la tabla.
CREATE INDEX IF NOT EXISTS ix_edificio_geografia
    ON catastro.edificio USING gist ((geom::geography));

-- ---------------------------------------------------------------------------
-- Licencias: qué se puede hacer legalmente con cada dato, con la cláusula en la mano
-- ---------------------------------------------------------------------------
-- Este esquema existe porque la plataforma no solo consulta datos: los transforma y los
-- sirve a terceros por suscripción, y eso son cosas jurídicamente distintas. La diferencia
-- está escrita en cláusulas concretas, y un permiso sin su cita es una opinión con aspecto
-- de dato: exactamente el mismo problema que una TIR inventada.
--
-- La regla que gobierna el esquema: EL SILENCIO NO AUTORIZA. Una fuente sin licencia
-- registrada no responde «permitido», responde «no consta».
CREATE SCHEMA IF NOT EXISTS licencia;

CREATE TABLE IF NOT EXISTS licencia.licencia (
    clave text PRIMARY KEY,
    nombre text NOT NULL,
    titular text NOT NULL,
    documento text,
    version text,
    -- La fecha del documento y la fecha en que NOSOTROS lo leímos son distintas y las dos
    -- importan: una licencia de 2016 leída ayer es fiable; leída en 2019, puede haber
    -- cambiado sin que nos enteremos.
    fecha_documento date,
    url text NOT NULL,
    consultada_en date NOT NULL,
    -- Verificada significa que se leyó el TEXTO OFICIAL, no un resumen ni una web que lo
    -- comenta. Sin esa distinción, una nota de prensa acabaría sosteniendo un permiso.
    verificada boolean NOT NULL DEFAULT false
);

CREATE TABLE IF NOT EXISTS licencia.clausula (
    id serial PRIMARY KEY,
    licencia text NOT NULL REFERENCES licencia.licencia(clave) ON DELETE CASCADE,
    -- uso_comercial, redistribucion_original, obra_derivada, atribucion, denominacion,
    -- fehaciencia, intensidad_descarga, revocacion...
    materia text NOT NULL,
    permitido text NOT NULL CHECK (permitido IN ('si', 'no', 'condicionado', 'no_consta')),
    condicion text,
    -- De qué parte del documento sale: «Requisitos de uso público, apartado 1». Sin esto
    -- habría que creerse el resumen en vez de poder ir a comprobarlo.
    referencia text NOT NULL,
    -- El texto EXACTO. Es lo que convierte este registro en contrastable.
    literal text NOT NULL,
    UNIQUE (licencia, materia, referencia)
);

-- Qué licencia cubre cada fuente de datos del sistema. La clave de fuente es la misma que
-- usa el registro de procedencia, para que ambas preguntas se hagan sobre el mismo dato.
CREATE TABLE IF NOT EXISTS licencia.fuente (
    fuente text PRIMARY KEY,
    licencia text NOT NULL REFERENCES licencia.licencia(clave) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_clausula_materia ON licencia.clausula (licencia, materia);

-- Lo que queda sin resolver aunque el texto esté leído. Se guarda aparte de las cláusulas
-- porque no es lo mismo no haber mirado una licencia que haberla mirado y toparse con una
-- pregunta que el documento no responde: la segunda es más peligrosa, porque el trabajo
-- parece terminado.
CREATE TABLE IF NOT EXISTS licencia.cuestion (
    id serial PRIMARY KEY,
    licencia text NOT NULL REFERENCES licencia.licencia(clave) ON DELETE CASCADE,
    asunto text NOT NULL,
    por_que text NOT NULL,
    preguntar_a text NOT NULL,
    resuelta boolean NOT NULL DEFAULT false,
    UNIQUE (licencia, asunto)
);

-- ---------------------------------------------------------------------------
-- Indicadores de e·sios (Red Eléctrica)
-- ---------------------------------------------------------------------------
-- El valor de estos datos para un almacenamiento no está en el precio medio nacional,
-- que es público y no distingue emplazamientos, sino en que las restricciones técnicas
-- son LOCACIONALES: se pagan donde la red las necesita. Por eso la dimensión geográfica
-- viaja en la clave primaria y no como un adorno.
CREATE TABLE IF NOT EXISTS mercado.indicador (
    id integer PRIMARY KEY,
    nombre text NOT NULL,
    descripcion text,
    actualizado_en timestamptz
);

CREATE TABLE IF NOT EXISTS mercado.valor_indicador (
    indicador integer NOT NULL REFERENCES mercado.indicador(id) ON DELETE CASCADE,
    momento timestamptz NOT NULL,
    -- Un mismo indicador se publica por zonas: sin el geo_id, dos zonas distintas se
    -- pisarían y el sistema perdería exactamente lo que hace útil este dato.
    geo_id integer NOT NULL DEFAULT 0,
    geo_nombre text,
    valor double precision NOT NULL,
    PRIMARY KEY (indicador, momento, geo_id)
);

CREATE INDEX IF NOT EXISTS ix_valor_indicador_momento
    ON mercado.valor_indicador (indicador, momento);

-- Qué se ha pedido ya. No es un registro de auditoría: es la condición de uso del token
-- convertida en código. REE prohíbe «peticiones redundantes, tal como información ya
-- descargada con anterioridad», y la única forma de cumplirlo de verdad es que el cliente
-- tenga que consultar esta tabla antes de abrir una conexión.
CREATE TABLE IF NOT EXISTS mercado.descarga_esios (
    indicador integer NOT NULL REFERENCES mercado.indicador(id) ON DELETE CASCADE,
    desde date NOT NULL,
    hasta date NOT NULL,
    pedido_en timestamptz NOT NULL DEFAULT now(),
    filas integer NOT NULL DEFAULT 0,
    PRIMARY KEY (indicador, desde, hasta)
);

-- Las capas de protección, partidas en trozos manejables.
-- Un espacio protegido puede tener 45.000 vértices, y cruzar cada edificio contra una
-- geometría así, miles de veces por municipio, mataba el proceso del servidor: PostgreSQL
-- se veía obligado a reiniciar entero para proteger la integridad. ST_Subdivide parte esos
-- polígonos en piezas pequeñas sin cambiar el área que cubren, y el índice espacial pasa a
-- descartar de verdad en vez de abrir monstruos.
CREATE TABLE IF NOT EXISTS capas.troceada (
    id serial PRIMARY KEY,
    capa text NOT NULL,
    geom geometry(Geometry, 4326) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_troceada_geom ON capas.troceada USING gist (geom);
CREATE INDEX IF NOT EXISTS ix_troceada_capa ON capas.troceada (capa);
