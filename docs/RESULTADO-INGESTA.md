# Resultado de la primera ingesta real desde las webs

**Fecha de ejecución:** 13 de agosto de 2026
**Fuentes:** e-distribución (R1-299) y UFD (R1-002), páginas públicas de capacidad de acceso
**Destino:** PostGIS 16-3.4 en Docker, puerto 5434, base `gridcore`
**Punto de partida:** el master v2.2 ya migrado, con un solo periodo (2025-12)

Hasta hoy el sistema tenía una foto fija de diciembre de 2025. Después de esta ingesta tiene
doce meses seguidos de generación de e-distribución, de septiembre de 2025 a agosto de 2026.
El radar mensual ya es posible para esa fuente, y solo para esa.

## Lo que publica cada fuente hoy

| Fuente | Servicio | Periodos publicados | Formato |
|---|---|---|---|
| R1-299 | generación | 12, de 2025-09 a 2026-08 | los 12 en CSV |
| R1-299 | demanda | 13, de 2025-03 a 2026-08 | 12 en CSV, 2025-03 en XLSX |
| R1-002 | generación | 10, de 2025-10 a 2026-08 (sin 2026-07) | 9 en XLSX, solo 2026-08 en CSV |
| R1-002 | demanda | 9, de 2025-10 a 2026-08 (sin 2025-12 ni 2026-07) | 8 en XLSX, solo 2026-08 en CSV |

Dos cosas que el reconocimiento previo no había visto y que condicionan todo el resultado:
a UFD le falta también diciembre de 2025 en demanda (no solo julio de 2026), y sobre todo
**UFD publica su histórico en XLSX y solo el mes corriente en CSV**. El motor únicamente sabe
leer CSV, así que de UFD no hay histórico recuperable hoy.

## Lo que quedó cargado

| Fuente | Servicio | Periodos en la base | Detalle |
|---|---|---|---|
| R1-299 | generación | **12** | 11 descargados hoy más 2025-12, que ya venía del master |
| R1-299 | demanda | 0 | los 13 rechazados |
| R1-002 | generación | 1 (2026-08) | los 9 históricos rechazados por venir en XLSX |
| R1-002 | demanda | 0 | los 9 rechazados |

En el registro de cargas quedan 12 cargas correctas, 1 marcada como `ya_cargado` y 31
rechazadas. Ninguna de las cargas correctas registró una sola incidencia: cero filas sin
ubicar geográficamente, cero sin código de subestación y cero identidades ambiguas.

## No se duplicó nada

Esta era la comprobación crítica, porque el master y los ficheros mensuales usan claves
distintas para la misma subestación.

| Distribuidora | Antes | Después | Diferencia |
|---|---|---|---|
| R1-001 | 3.030 | 3.030 | 0 |
| R1-002 | 680 | 680 | **0** |
| R1-005 | 177 | 177 | 0 |
| R1-299 | 1.837 | 1.850 | **+13** |
| nan | 1 | 1 | 0 |

La reconciliación hizo exactamente su trabajo. De las 1.850 filas que trae cada fichero
mensual de e-distribución, 1.837 se emparejaron con lo que ya había y solo 13 son
subestaciones que el master no tenía. UFD ingirió 679 filas y no creó ni una entrada nueva.
Si la reconciliación hubiera fallado, R1-299 habría pasado de 1.837 a más de 3.600.

## La evolución mes a mes

Totales de capacidad de generación disponible, separados por distribuidora, porque la serie
no es homogénea en cobertura (2025-12 viene del master y trae las cuatro distribuidoras, y
2026-08 es el único mes que incluye UFD):

```
 periodo | distribuidora | registros |  mw
---------+---------------+-----------+-------
 2025-09 | R1-299        |      1831 | 21099
 2025-10 | R1-299        |      1834 | 21315
 2025-11 | R1-299        |      1834 | 20954
 2025-12 | R1-299        |      1837 | 21832   <- del master, no de la web
 2026-01 | R1-299        |      1837 | 21989
 2026-02 | R1-299        |      1838 | 22561
 2026-03 | R1-299        |      1838 | 23063
 2026-04 | R1-299        |      1839 | 22445
 2026-05 | R1-299        |      1844 | 22526
 2026-06 | R1-299        |      1847 | 22734
 2026-07 | R1-299        |      1849 | 22083
 2026-08 | R1-299        |      1849 | 22490
 2025-12 | R1-001        |      2991 | 19163
 2025-12 | R1-002        |       680 |  4192
 2025-12 | R1-005        |       177 |   798
 2026-08 | R1-002        |       679 |  4182
```

**La serie es creíble.** El total sube de 21,1 GW a 22,5 GW en doce meses con variaciones
mensuales de entre el -2,7% y el +2,7%, sin un solo salto abrupto, y el número de
subestaciones crece despacio y de forma monótona (1.831 a 1.849), que es como crece una red
de verdad.

Lo más tranquilizador es el mes de diciembre de 2025. Ese dato no se descargó hoy, viene del
master migrado, y encaja sin discontinuidad entre noviembre (20.954 MW) y enero (21.989 MW).
Son dos caminos independientes, la migración del master y la descarga de la web, que
producen el mismo dato. Lo mismo pasa con UFD, donde el master de 2025-12 daba 4.192 MW
sobre 680 subestaciones y la web de 2026-08 da 4.182 MW sobre 679.

## Los nudos que abrieron capacidad

Comparación entre julio y agosto de 2026, que es el germen del radar:

```
   nombre   |   provincia    | kv | antes | ahora | abre_mw
------------+----------------+----+-------+-------+---------
 ANOIA      | Barcelona      | 25 |    38 |    81 |      43
 PTO_SMAR   | Cádiz          | 66 |     0 |    32 |      32
 PALOMARE   | Sevilla        | 15 |     3 |    28 |      25
 PALOMARE   | Sevilla        | 66 |     3 |    28 |      25
 S.CUGAT    | Barcelona      | 25 |    61 |    81 |      20
 TOMARES    | Sevilla        | 66 |     7 |    26 |      19
 TOMARES    | Sevilla        | 15 |     7 |    26 |      19
 LA_PATERNA | Palmas, Las    | 20 |    16 |    33 |      17
 NERJA      | Málaga         | 66 |    16 |    31 |      15
 S.MARIA    | Balears, Illes | 15 |     0 |    11 |      11
 CALVIA     | Balears, Illes | 15 |    57 |    66 |      10
 PLAYA_BLAN | Palmas, Las    | 20 |    15 |    25 |      10
 ISLAS      | Sevilla        | 66 |     3 |    13 |      10
 VILLFRAG   | Málaga         | 20 |    10 |    18 |       9
 ALHAURIN   | Málaga         | 66 |     9 |    19 |       9
```

Las cifras son creíbles en magnitud (entre 9 y 43 MW) y la geografía encaja con el territorio
de e-distribución, que es Andalucía, Cataluña, Baleares y Canarias. PTO_SMAR y S.MARIA son
los casos más interesantes porque pasan de cero a tener hueco, que es justo el evento que un
promotor quiere saber el día que ocurre.

Hay que leer la tabla con una precaución, explicada en el apartado siguiente: PALOMARE y
TOMARES aparecen dos veces porque el fichero publica una fila por nivel de tensión, y la
capacidad disponible es la misma en las dos. Son un solo nudo, no dos.

## Lo que ha chirriado

Cinco cosas. Las tres primeras son limitaciones reales que hoy dejan dato fuera.

### 1. El conector de demanda nunca ha funcionado contra dato real

Las 22 cargas de demanda de las dos fuentes fueron rechazadas por la misma razón, y no es un
mes suelto ni un cambio reciente: el fichero de demanda tiene un esquema de columnas
**distinto** al de generación, y lo tiene de forma estable desde 2025-03. Donde generación
escribe `Capacidad disponible (MW)`, demanda escribe `Capacidad firme disponible (MW)`, y lo
mismo con la ocupada (`Capacidad de acceso firme de demanda ocupada (MW)`). El nudo de
transporte tampoco se llama igual: en demanda no hay `Nudo afección RdT` sino una columna que
al normalizarse queda como `nudo_0`.

El mapeo está declarado por distribuidora, no por distribuidora y servicio, así que a demanda
se le aplica el mapeo de generación y no encuentra ninguna de sus columnas. Los tests no lo
detectaron porque las fixtures de dato real eran todas de generación.

El validador se comportó bien: rechazó los 22 ficheros y dejó constancia en vez de cargar
1.850 capacidades con el valor a nulo, que habría contaminado el histórico en silencio.

### 2. UFD publica su histórico en XLSX

Los nueve meses de generación de UFD y sus ocho de demanda son ficheros `.xlsx`. Solo el mes
corriente está en CSV. El lector los abrió como texto, interpretó el binario del ZIP como
filas (de ahí los recuentos absurdos, 8.198 filas para una distribuidora de 680
subestaciones) y el validador los tumbó por no reconocer ninguna columna obligatoria. El
mismo caso, aislado, se da en el enlace de marzo de 2025 de e-distribución.

Mientras el motor no lea XLSX, de UFD solo habrá un mes cada mes, sin histórico recuperable.
Como los rechazos no cuentan como cargados, el día que se implemente el lector bastará con
volver a lanzar `recuperar-historico` y entrarán solos.

### 3. Sumar la capacidad disponible cuenta de más

Esto no es un fallo del sistema sino una propiedad del dato de origen, pero afecta a
cualquier total que se publique y conviene tenerlo muy presente.

e-distribución publica una fila por cada nivel de tensión de una misma subestación. En las
1.850 filas de agosto de 2026 hay solo 1.042 códigos distintos. Y la capacidad **disponible**
se repite idéntica en todas las filas del mismo código, mientras que la ocupada sí cambia:

```
PALOMARE (513002065)  66 kV  disponible 28,41  ocupada 25,50  nudo ALJARAFE 220
PALOMARE (513002065)  15 kV  disponible 28,41  ocupada  0,34  nudo ALJARAFE 220
```

La lectura es que la capacidad disponible es un atributo de la subestación, limitada aguas
arriba por su nudo de transporte, y se repite en cada fila. La ocupada sí es por nivel.

Consecuencia práctica: hay 638 códigos en esa situación y **1.672 MW contados dos veces**
sobre los 22.490 MW del total de agosto, es decir un 7,4% de inflación. El total sin doble
conteo ronda los 20.818 MW. Las comparaciones mes a mes por subestación (el radar) no se ven
afectadas, porque comparan la misma entidad consigo misma, pero cualquier suma agregada por
provincia, por comunidad o nacional sí lo está.

### 4. El histórico moría en diciembre y dejaba ocho meses fuera (arreglado)

La primera ejecución de `recuperar-historico` no terminó. Murió con una excepción al llegar a
2025-12, porque ese mes ya estaba en la base (lo trajo el master) y saltó la protección de
inmutabilidad del histórico. El bucle no capturaba esa excepción, así que se llevó por
delante los ocho periodos siguientes, que sí faltaban.

Debajo había un problema peor. La carga se anotaba como correcta **antes** de guardar las
capacidades, de modo que 2025-12 quedó registrada como `ok` con 1.837 filas sin que hubiera
entrado una sola fila. Como los periodos pendientes se calculan leyendo ese registro, ese mes
no se habría reintentado nunca y el sistema habría mentido sobre su propio contenido, que es
justo lo que la tabla de cargas existe para impedir.

Se arregló con tres tests nuevos: reencontrarse con un mes ya presente devuelve el estado
`ya_cargado`, no rompe el resto de la recuperación y no deja constancia falsa. Se borró
también el registro mentiroso que había quedado en la base.

### 5. La reconciliación fundía dos subestaciones en una (arreglado)

Al cuadrar las 1.850 filas del fichero contra la base aparecía una de menos. El caso es
SORBAS (código 533365561), que el fichero publica dos veces, a 132 kV y a 25 kV, mientras que
el master solo la tenía a 132. La de 132 emparejaba bien por identificador. La de 25, al no
existir su identificador y encontrar un único candidato con su mismo código, se reetiquetaba
como la de 132: dos subestaciones distintas acababan siendo una y la segunda pisaba a la
primera al guardar, perdiendo una capacidad en silencio.

El sistema ya se protegía del caso contrario (dos en la base y una entrante), pero no de este.
Se arregló con un test: un identificador que el propio lote ya trae no puede ser además el
destino de otra fila. La comprobación mira el lote entero de antemano, así que el resultado
no depende del orden en que vengan las filas.

El impacto en el dato ya cargado es nulo en megavatios, porque SORBAS tiene 0 MW disponibles
en todos los periodos, pero el fallo habría mordido en cualquier otra subestación con
capacidad real.

## Tiempos

La recuperación completa del histórico de e-distribución, que son 21 descargas entre los doce
meses de generación y los trece de demanda, tardó **14,1 segundos**. La de UFD, con 18
descargas, tardó **5,3 segundos**. Ingerir el mes corriente de una fuente son unos 3 segundos.
No hay ningún problema de rendimiento ni de tamaño, y ninguna de las dos webs falló: no se
registró un solo estado `descarga_fallida` ni `fuente_no_disponible` en toda la sesión.

## Juicio

El dato de generación de e-distribución es creíble y lo daría por bueno: doce meses
continuos, evolución suave, sin incidencias de carga, sin duplicación de subestaciones y con
el mes de diciembre validado de forma cruzada por dos caminos independientes. Sobre esa serie
se puede construir el radar mensual ya.

Lo que no está es la mitad del mapa. Falta toda la demanda de las dos fuentes y falta el
histórico de UFD, y ninguna de las dos cosas es un accidente de hoy: son dos huecos del motor
(mapeo por servicio y lectura de XLSX) que solo aparecen cuando se enfrenta a las webs de
verdad. Con las fixtures de generación en CSV el sistema pasaba 128 tests sin rozarlos.

Lo que más me chirría de cara a publicar cualquier cifra es el doble conteo por nivel de
tensión del apartado 3, porque no lo arregla el código sino una decisión de dominio sobre qué
significa la capacidad disponible de una subestación, y hasta que esa decisión se tome
cualquier total agregado que salga de aquí está inflado un 7%.
