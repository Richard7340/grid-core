# Resultado de la migración real del master

**Fecha de ejecución:** 13 de agosto de 2026
**Origen:** `torre:~/Desktop/THE_CODEX_MAX_MIN/renovables/02_modulos/capacidad_REE/data/subestaciones_master.json`
**Master:** versión 2.2, última actualización 2025-12-19 12:25, 25 MB
**Periodo cargado:** 2025-12 (único mes disponible en este master)
**Destino:** PostGIS 16-3.4 en Docker, puerto 5434

## Recuentos obtenidos

| Métrica | Valor |
|---|---|
| Subestaciones de distribución | 5.725 |
| Nudos de transporte (RdT) | 937 |
| Registros de capacidad | 11.400 |
| Periodos distintos | 1 (2025-12) |
| Subestaciones sin geometría | 1 |
| Subestaciones sin CCAA | 1 |

Los dos primeros números coinciden exactamente con lo esperado (5.725 y 937) y con lo que
declara el propio `metadata` del master.

## Reparaciones

**Coordenadas: 28 reparadas, 1 irreparable.**

Aquí hay una desviación importante respecto a lo que decía el plan de fase. El plan y el
spec hablaban de **829 subestaciones sin coordenadas WGS84 (14%)**. Ese número no se
corresponde con este master. El `metadata` del propio fichero declara
`subestaciones_con_wgs84: 5696` sobre 5.725, es decir **29 sin coordenadas (0,5%)**, y la
lectura del fichero lo confirma: 29 sin WGS84 en origen, de las cuales 28 tienen UTM
(huso 30, todas) y una no. Se repararon las 28 y quedó 1.

Conclusión: el módulo `capacidad_REE` de la torre ya cerró ese hueco en algún momento
entre la redacción del spec y hoy. El código de reparación funciona (28 de 28 posibles),
pero el problema que venía a resolver ya casi no existe. La cifra de 829 debe corregirse
en el spec y en el plan, porque cualquiera que los lea hoy espera un agujero que no está.

La única irreparable es el registro `NAN_nan_0`, que no es una subestación: es basura que
se coló desde pandas al generar el master (`distribuidora: "nan"`, `provincia: "nan"`,
`municipio: "nan"`, `utm_x: 0.0`, `utm_y: 0.0`, nombre vacío). Es también la única sin
CCAA y la que produce la distribuidora `nan` en el boletín. No es un fallo de grid-core,
es suciedad en el origen.

**CCAA: 3.887 reparadas, 1 irreparable.**

Aquí sí cuadra con lo previsto (3.888 esperadas). Las 3.887 se resolvieron desde la
provincia. La única que queda es, otra vez, `NAN_nan_0`, cuya provincia es literalmente
la cadena "nan".

## Tiempo de carga y emulación amd64

```
$ time uv run grid migrar --master data/subestaciones_master.json --rehacer
...
uv run grid migrar ...  0,54s user 0,15s system 17% cpu 3,882 total
```

Primera pasada: **3,88 segundos**. Segunda pasada (con todo ya cargado, ejercitando los
`ON CONFLICT DO UPDATE`): **4,02 segundos**, con recuentos idénticos, así que la carga es
idempotente sobre dato real.

**La emulación amd64 no es un problema.** Cuatro segundos para leer 25 MB de JSON e
insertar 18.062 filas (5.725 + 937 + 11.400) es perfectamente aceptable. No hay motivo
para cambiar de imagen por rendimiento en esta fase. Si algún día la carga pasa a ser
mensual y acumulativa, con decenas de periodos, conviene volver a medir, pero hoy no
duele.

## La consulta espacial: cinco subestaciones más cercanas a la Puerta del Sol

```
   nombre    | provincia | distribuidora | km
-------------+-----------+---------------+----
 EMBAJADO T2 | Madrid    | R1-001        |  1
 EMBAJADO T2 | Madrid    | R1-001        |  1
 EMBAJADO T3 | Madrid    | R1-001        |  1
 NORTE       | Madrid    | R1-002        |  2
 NORTE       | Madrid    | R1-002        |  2
```

**El resultado es creíble.** Embajadores es un barrio del centro de Madrid, pegado a Sol,
y la distancia de 1 km es la correcta. La subestación NORTE a 2 km también encaja. No
aparece nada de Galicia ni de Canarias a tres kilómetros de Sol, que era el síntoma que
habría delatado un lío de husos o de orden lon/lat.

Como comprobación adicional, las 5.724 subestaciones con geometría caen todas dentro del
recuadro que engloba España y Canarias (lon entre -18,5 y 4,5; lat entre 27 y 44). Ninguna
en el punto (0,0), que es el sitio donde suelen acabar las coordenadas mal convertidas.

Los nombres repetidos (dos "EMBAJADO T2", dos "NORTE") son entradas distintas del master
con identificador propio, normalmente niveles de tensión diferentes en el mismo
emplazamiento. No son duplicados de carga: la clave primaria es el id y la segunda pasada
no creó filas nuevas.

## La consulta de negocio: hueco de generación por comunidad

Subestaciones de distribución con más de 5 MW disponibles para generación, diciembre 2025:

```
         ccaa         | con_hueco | subestaciones_con_dato | mw_disponibles
----------------------+-----------+------------------------+----------------
 Catalunya            |       159 |                    357 |          16163
 Comunidad de Madrid  |       367 |                    581 |          11679
 Comunidad Valenciana |       148 |                    427 |           8462
 Andalucía            |        68 |                    822 |           2306
 Galicia              |        45 |                    235 |           1708
 Illes Balears        |        32 |                     44 |           1453
 Canarias             |        40 |                     46 |           1213
 Extremadura          |        18 |                    262 |            571
 Cantabria            |        17 |                    114 |            525
 Asturias             |         5 |                     43 |            383
 País Vasco           |        12 |                    495 |            371
 Castilla-La Mancha   |        11 |                    443 |            273
 La Rioja             |         4 |                    124 |            123
 Navarra              |         4 |                    240 |            109
 Región de Murcia     |         3 |                    165 |             46
 Cataluña             |         2 |                      2 |             34
 Castilla y León      |         4 |                    803 |             33
 Aragón               |         1 |                    458 |              9
 C.León               |         0 |                     21 |
 C.La Mancha          |         0 |                      3 |
```

La foto tiene sentido de mercado: Castilla y León (803 subestaciones con dato, solo 4 con
hueco y 33 MW en total) y Aragón (458, una sola con hueco, 9 MW) están saturadas, que es
justo la realidad conocida de las comunidades donde más renovable se ha conectado. El
hueco vive donde hay red densa y consumo, no donde hay recurso.

## Lo que ha chirriado

Cuatro cosas, dos de ellas serias.

### 1. La clave ajena reventó la carga (resuelto, pero con decisión de diseño detrás)

La primera ejecución falló en seco:

```
psycopg.errors.ForeignKeyViolation: insert or update on table "subestacion"
violates foreign key constraint "subestacion_nudo_rdt_id_fkey"
DETAIL:  Key (nudo_rdt_id)=(AIALA 220) is not present in table "nudo_rdt".
```

De las 5.686 subestaciones que declaran nudo de transporte, **1.127 (el 20%) nombran un
nudo que no está en el bloque `nudos_rdt` del master**. Son 101 nombres distintos. De
ellos, 14 son diferencias de escritura resolubles normalizando (`SANGUESA 220` frente a
`SANGÜESA 220`, `Mataporquera 220 kV` frente a `MATAPORQUERA 220`) y los otros 87 son
nudos que sencillamente no están en la lista de REE (`LA ELIANA (LIRI) 400` con 64
subestaciones colgando, `GATIKA 220` con 63, `TORRENTE REE 400` con 37).

Esto no lo contemplaba el plan porque el fixture de pruebas era demasiado limpio: su única
subestación apuntaba a su único nudo. Un caso perfecto que el dato real no cumple.

La decisión tomada, que conviene revisar, es no perder nada: se añadió la columna
`red.subestacion.nudo_rdt_declarado`, que guarda siempre el nudo tal como lo nombra la
distribuidora, y se deja `nudo_rdt_id` a NULL cuando ese nudo no existe como entidad. El
recuento sale por pantalla en cada migración. Las alternativas descartadas eran inventar
937+87 nudos vacíos (falsear la lista de REE) o tirar el nombre a la basura (perder el 20%
de la topología transporte-distribución).

### 2. La capacidad de los 937 nudos de transporte NO se está cargando

Este es el hallazgo gordo y no está arreglado.

```
 entidad_tipo | servicio | count
--------------+----------+-------
 rdd          | dem      |  5714
 rdd          | gen      |  5686
```

Cero filas con `entidad_tipo = 'rdt'`. Los 937 nudos entran en la base como cáscaras
vacías: sin capacidad y sin geometría.

El motivo es que el lector asume para los nudos el mismo esquema que para las
subestaciones, `capacidad[servicio][periodo]{disponible_mw, ocupada_mw, ...}`, cuando el
master usa otro completamente distinto:
`capacidad[periodo][servicio]{mges_rdt, mpe_rdt, mges_rdd, mpe_rdd}`, más bloques
`otorgada`, `en_curso`, `margen_total` y `criterio_limitante`. Como el lector accede con
`.get(...) or {}`, no falla: se calla y no lee nada.

El fixture de pruebas volvió a tapar el problema, porque inventaba para el nudo la
estructura de la subestación (`"capacidad": {"generacion": {"2025-12": {"disponible_mw": 120.0}}}`),
que en el master real no existe.

No lo he arreglado a propósito. Meter esos datos exige una decisión de dominio que no me
corresponde tomar sola: MGES y MPE no son lo mismo que "disponible_mw", y hay que decidir
si el margen de transporte se mapea sobre la tabla `capacidad` actual o merece su propia
tabla. Es lo primero que hay que resolver, porque el margen de RdT es justo el dato que un
promotor mira antes que ningún otro.

### 3. Los 486 nudos con coordenadas en origen se están tirando

El `metadata` declara `nudos_rdt_con_ubicacion: 486`, y en efecto 486 nudos traen un bloque
`ubicacion` con `lat`, `lon` y `coord_source` (por ejemplo gridkit). El lector del master
nunca los mira, así que los 937 acaban con `geom` a NULL. Es un arreglo barato (leer dos
campos), pero queda fuera del alcance de esta tarea.

### 4. Los nombres de CCAA vienen sucios del origen

En la base conviven `Catalunya` (357) y `Cataluña` (2), `Castilla y León` (812) y `C.León`
(21), `Castilla-La Mancha` (443) y `C.La Mancha` (3). Los nombres canónicos los pone
nuestra reparación; los sucios vienen de las subestaciones que ya traían CCAA en el master.
La consecuencia práctica es que cualquier agrupación por comunidad parte los datos en dos
filas, como se ve en la tabla de arriba. Hace falta normalizar también las que ya vienen
rellenas, no solo rellenar las vacías.

### Nota de operación

La suite de tests hace TRUNCATE sobre la misma base que usa la migración real
(`gridcore` en el 5434). Ejecutar `pytest` después de cargar el master vacía la base. O se
separa la base de pruebas, o hay que recargar tras cada suite.
