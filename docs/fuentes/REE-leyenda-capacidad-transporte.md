# Leyenda oficial de REE (hoja «Leyenda» de su fichero de capacidad)

Transcrita del Excel `2026_08_03_GRT_generacion.xlsx` descargado de ree.es el 2026-08-14.
Es el diccionario autorizado de la capacidad de acceso a la red de transporte.

## Lo que más condiciona el diseño

- **MGES y MPE no son lo mismo y no se pueden confundir.** MGES son módulos de generación
  síncronos (o MPE con compensador síncrono); MPE son módulos de parque eléctrico, que es
  lo que es una fotovoltaica o un parque eólico normal. **La capacidad para MPE incluye
  además el criterio de cortocircuito (WSCR) y suele ser más restrictiva.** Mirar la MGES
  creyendo que vale para una FV es engañarse.
- **La capacidad total es el MÍNIMO de los márgenes** de cada criterio (estático, dinámico,
  WSCR), no la suma ni la media.
- **El almacenamiento stand-alone tiene criterio estático propio**, distinto del de generación.
- **La capacidad puede ser ZONAL, no nodal**: los binudos y las zonas comparten capacidad, y
  para conocerla hay que consultar el «Diccionario de zonas» que REE publica aparte, en la
  misma URL. **Sin ese fichero, la capacidad de un nudo en zona compartida está incompleta.**
- **Límite por posición**: 600 MW a 400 kV y 400 MW a 220 kV en el sistema peninsular.
- **RDL 7/2026: hay capacidad liberada específicamente para autoconsumo en nudos de concurso.**

## Transcripción literal

NOMBRES Y TENSIÓN DEL NUDO:

Identificador del nombre del nudo de la red de transporte y su nivel de tensión [kV]. Se
muestran todos los nudos de la red de transporte  sin perjuicio de que exista o no capacidad
disponible.

Código de subestación: Código único de activo regulado conforme a la Circular 1/2025, de 22 de
julio.

POSICIONES DE GENERACIÓN / ALMACENAMIENTO:

Se muestra en esta columna el número de posiciones de generación y/o almacenamiento en la red
de transporte:      ● A LA RED DE TRANSPORTE: indica el número de posiciones en la red de
transporte dedicadas a la conexión de generación/almacenamiento, ya sean Existente(s) (E) o
Planificada(s) (P)      ● A LA RED DE DISTRIBUCIÓN: indica el número de posiciones desde el
nudo de la red de transporte de apoyo a la red de distribución, ya sean Existente(s) (E) o
Planificada(s) (P)

* Las posiciones marcadas corresponden con posiciones planificadas específicamente para
generación de emergencia. Teniendo en cuenta la motivación específica con la que se ha
planificado la posición junto con el carácter no permanente de la generación en ella
conectada, no son posiciones en las que se puedan iniciar procedimientos de acceso y conexión
para instalaciones cuya naturaleza difiera de la de generación de emergencia.

CRITERIO DE POTENCIA DE CORTOCIRCUITO (WSCR):

● CAPACIDAD DE ACCESO NODAL: Valor de capacidad de acceso en el nudo resultante al aplicar la
metodología del criterio WSCR establecida en las Especificaciones de Detalle (ED).      ●
BINUDOS: indica mediante identificadores alfanuméricos los nudos que conforman las dos partes
del binudo, ya que estas dos partes conforman una zona a efectos del otorgamiento de capacidad
de acceso ya que comparten capacidad. Para conocer la capacidad de la zona, es necesario
consultarla en el archivo de “Dicccionario de zonas” publicado en www.ree.es, en la misma URL
que el presente archivo.      ● AFECCIÓN DE COMPENSADORES SÍNCRONOS (CS) A SEGURIDAD DEL
SISTEMA: Este campo informa del estado del nudo en cuanto a los niveles máximos de corriente
de cortocircuito (Icc). El campo informa sobre dos cuestiones, de acuerdo a lo establecido en
las ED:                               - “Superación valor max Icc”. En este caso, la corriente
de cortocircuito está cercana al límite máximo soportado por la red de transporte, por lo que
no se permitirá la instalación de compensadores síncronos en dicho nudo para aprovechar la
capacidad que pueda resultar, siendo estas solictudes denegadas.
- “Riesgo de interacciones”. Estos nudos están cercanos a subestaciones en las que existen
conectados en la red de transporte grandes equipos de electrónica de potencia (HVDC,
FACTS...). En estos nudos el OS recomienda la no inclusión de compensadores síncronos.      ●
MARGEN NO OCUPADO: Valor de margen de capacidad, es decir, diferencia entre el valor de la
capacidad nodal o zonal por criterio WSCR, según el que limite, y la capacidad de acceso
otorgada. A este respecto, y para este criterio en particular, la capacidad de acceso otorgada
contabilizada en la red de distribución es la conectada únicamente en el primer nivel de
transformación, en línea con lo expuesto en las ED.

CRITERIO ESTÁTICO GENERACIÓN:

● CAPACIDAD DE ACCESO NODAL: Valor de capacidad de acceso en el nudo resultante de aplicar la
metodología del criterio estático establecida en las ED.       ● ZONA CON CAPACIDAD COMPARTIDA
A LA QUE PERTENECE EL NUDO: indica mediante identificadores los nudos que conforman las zonas
con capacidad compartida por criterio estático. Para conocer la capacidad de la zona, es
necesario consultarla en el “diccionario de zonas” publicado en www.ree.es, en la misma URL
que el presente archivo.      ● MARGEN NO OCUPADO: Valor de margen de capacidad, es decir,
diferencia entre el valor de la capacidad nodal o zonal por criterio estático, según el que
limite, y la capacidad de acceso otorgada en el nudo.

CRITERIO ESTÁTICO ALMACENAMIENTO:

● CAPACIDAD DE ACCESO NODAL: Valor de capacidad de acceso en el nudo resultante de aplicar la
metodología del criterio estático para instalaciones de almacenamiento stand-alone establecida
en las ED.       ● ZONA CON CAPACIDAD COMPARTIDA A LA QUE PERTENECE EL NUDO: indica mediante
identificadores los nudos que conforman las zonas con capacidad compartida por criterio
estático. Para conocer la capacidad de la zona, es necesario consultarla en el “diccionario de
zonas” publicado en www.ree.es      ● MARGEN NO OCUPADO: Valor de margen de capacidad, es
decir, diferencia entre el valor de la capacidad nodal o zonal por criterio estático, según el
que limite, y la capacidad de acceso otorgada en el nudo.

CRITERIO DINÁMICO:

● CAPACIDAD DE ACCESO NODAL: Valor de capacidad de acceso en el nudo resultante de aplicar la
metodología del criterio dinámico para un nudo establecida en las ED. En las ocasiones en
donde ha sido posible trasladarlo directamente, se ha internalizado el valor de la limitación
interna por configuración de nudo.      ● ZONA CON CAPACIDAD COMPARTIDA A LA QUE PERTENECE EL
NUDO: indica mediante identificadores los nudos que conforman las zonas con capacidad
compartida por criterio dinámico. Para conocer la capacidad de la zona, es necesario
consultarla en el “diccionario de zonas” publicado en www.ree.es, en la misma URL que el
presente archivo.      ● LIMITACIÓN INTERNA POR CONFIGURACIÓN DEL NUDO: En los nudos cuya
subestación tiene configuración de interruptor y medio, anillo o NSR, se introducen
limitaciones por configuración del nudo, en aras de limitar la generación conectada a un mismo
diámetro o calle de la subestación y evitar pérdidas de generación por concentración de
generación en dicho diámetro o calle. Donde este límite ha sido directamente trasladable,
siempre y cuando resultara limitante, se ha internalizado este valor dentro de la capacidad de
acceso nodal por criterio dinámico. Este valor constituye una limitación de la capacidad de
acceso que puede ser otorgada en la posición.      ● MARGEN NO OCUPADO: Valor de margen de
capacidad, es decir, diferencia entre el valor de la capacidad nodal o zonal por criterio
dinámico, según el que limite, y la capacidad de acceso otorgada en el nudo.

SITUACIÓN NUDO CAPACIDAD DE ACCESO OTORGADA:

● CAPACIDAD DE ACCESO OTORGADA MGE: Valor de capacidad de acceso ya otorgada en el nudo para
módulos de generación eléctricos (MGE) con conexión directa a la red de transporte y a los
conectados a la red de distribución con afección significativa sobre la red de transporte.
Correspondiente a MGE puestos en servicio y con permiso de acceso ya otorgado pendientes de
puesta en servicio.       ● CAPACIDAD DE ACCESO OTORGADA MGES: Valor de capacidad de acceso ya
otorgada en el nudo para módulos de generación síncronos (MGES) con conexión directa a la red
de transporte y a los conectados a la red de distribución con afección significativa sobre la
red de transporte. Correspondiente a MGES puestos en servicio y con permiso de acceso ya
otorgado pendientes de puesta en servicio.      ● CAPACIDAD DE ACCESO OTORGADA MPE CON
AFECCIÓN WSCR: Valor de capacidad de acceso ya otorgada en el nudo para módulos de parque
eléctrico (MPE) con conexión directa a la red de transporte y a los conectados a la red de
distribución con afección significativa sobre la red de transporte, y ubicados en nudos donde
exista o esté planificada una transformación directa a la red de transporte. Correspondiente a
MPE puestos en servicio y con permiso de acceso ya otorgado pendientes de puesta en servicio.
● CAPACIDAD DE ACCESO OTORGADA MPE SIN AFECCIÓN WSCR: Valor de capacidad de acceso ya otorgada
en el nudo para módulos de parque eléctrico (MPE) que incluyan compensadores síncronos con
conexión directa a la red de transporte y a los conectados a la red de distribución sin
afección significativa sobre la red de transporte, y ubicados en nudos donde no exista o no
esté planificada una transformación directa a la red de transporte. Correspondiente a MPE
puestos en servicio y con permiso de acceso ya otorgado pendientes de puesta en servicio.
● CAPACIDAD DE ACCESO OTORGADA MPE: Valor de capacidad de acceso ya otorgada en el nudo para
módulos de parque eléctrico (MPE) con conexión directa a la red de transporte y a los
conectados a la red de distribución con afección significativa sobre la red de transporte.
Correspondiente a MPE puestos en servicio y con permiso de acceso ya otorgado pendientes de
puesta en servicio.       ● CAPACIDAD DE ACCESO OTORGADA GEN: Valor de capacidad de acceso ya
otorgada en el nudo para instalaciones de generación (GEN) con conexión directa a la red de
transporte y a los conectados a la red de distribución con afección significativa sobre la red
de transporte. GEN puestos en servicio y con permiso de acceso ya otorgado pendientes de
puesta en servicio.       ● CAPACIDAD DE ACCESO OTORGADA ALM: Valor de capacidad de acceso ya
otorgada en el nudo para instalaciones de almacenamiento (ALM) con conexión directa a la red
de transporte y a los conectados a la red de distribución con afección significativa sobre la
red de transporte. ALM puestos en servicio y con permiso de acceso ya otorgado pendientes de
puesta en servicio.

SITUACIÓN NUDO CAPACIDAD DE ACCESO EN CURSO:

● CAPACIDAD DE ACCESO SOLICITADA EN CURSO Y PENDIENTE DE RESOLVER MGE: Valor de capacidad de
acceso solicitada y pendiente de resolver en el nudo para módulos de generación eléctricos
(MGE) con conexión directa a la red de transporte y a los conectados a la red de distribución
con afección significativa sobre la red de transporte.       ● CAPACIDAD DE ACCESO SOLICITADA
EN CURSO Y PENDIENTE DE RESOLVERMGES: Valor de capacidad de acceso solicitada y pendiente de
resolver en el nudo para módulos de generación síncronos (MGES) con conexión directa a la red
de transporte y a los conectados a la red de distribución con afección significativa sobre la
red de transporte.      ● CAPACIDAD DE ACCESO SOLICITADA EN CURSO Y PENDIENTE DE RESOLVER MPE
CON AFECCIÓN WSCR: Valor de capacidad de acceso solicitada y pendiente de resolver en el nudo
para módulos de parque eléctrico (MPE) con conexión directa a la red de transporte y a los
conectados a la red de distribución con afección significativa sobre la red de transporte, y
ubicados en nudos donde exista o esté planificada una transformación directa a la red de
transporte.      ● CAPACIDAD DE ACCESO SOLICITADA EN CURSO Y PENDIENTE DE RESOLVER MPE SIN
AFECCIÓN WSCR: Valor de capacidad de acceso solicitada y pendiente de resolver en el nudo para
módulos de parque eléctrico (MPE) que incluyan compensadores síncronos con conexión directa a
la red de transporte y a los conectados a la red de distribución sin afección significativa
sobre la red de transporte, y ubicados en nudos donde no exista o no esté planificada una
transformación directa a la red de transporte.      ● CAPACIDAD DE ACCESO SOLICITADA EN CURSO
Y PENDIENTE DE RESOLVER MPE: Valor de capacidad de acceso solicitada y pendiente de resolver
en el nudo para módulos de parque eléctrico (MPE) con conexión directa a la red de transporte
y a los conectados a la red de distribución con afección significativa sobre la red de
transporte.       ● CAPACIDAD DE ACCESO SOLICITADA EN CURSO Y PENDIENTE DE RESOLVER GEN: Valor
de capacidad de acceso solicitada y pendiente de resolver en el nudo para instalaciones de
generación (GEN) con conexión directa a la red de transporte y a los conectados a la red de
distribución con afección significativa sobre la red de transporte.       ● CAPACIDAD DE
ACCESO SOLICITADA EN CURSO Y PENDIENTE DE RESOLVER ALM: Valor de capacidad de acceso
solicitada y pendiente de resolver en el nudo para instalaciones de almacenamiento (ALM) con
conexión directa a la red de transporte y a los conectados a la red de distribución con
afección significativa sobre la red de transporte.

CAPACIDAD DE ACCESO TOTAL:

● CAPACIDAD DE ACCESO TOTAL GENERACIÓN MGES: Valor de capacidad de acceso total en el nudo
para instalaciones de generación de tipo MGES. Este valor corresponderá al mínimo de los
márgenes no ocupados calculados según los criterios estático generación y dinámico, tal como
se establece en las ED, y mostrados en las secciones correspondientes de esta tabla.      ●
CAPACIDAD DE ACCESO TOTAL GENERACIÓN MPE: Valor de capacidad de acceso  total en el nudo para
instalaciones de generación de tipo MPE. Este valor corresponderá al mínimo de los márgenes no
ocupados calculados según los criterios de potencia de cortocircuito (WSCR), estático
generación y dinámico tal como se establece en las ED, y mostrados en las secciones
correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO TOTAL ALMACENAMIENTO MGES: Valor de
capacidad de acceso total en el nudo para instalaciones de almacenamiento stand-alone de tipo
MGES. Este valor corresponderá al mínimo de los márgenes no ocupados calculados según los
criterios estático almacenamiento y dinámico, tal como se establece en las ED, y mostrados en
las secciones correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO TOTAL ALMACENAMIENTO
MPE: Valor de capacidad de acceso  total en el nudo para instalaciones de generación de tipo
MPE. Este valor corresponderá al mínimo de los márgenes no ocupados calculados según los
criterios de potencia de cortocircuito (WSCR), estático almacenamiento y dinámico tal como se
establece en las ED, y mostrados en las secciones correspondientes de esta tabla.

CRITERIOS LIMITANTES:

● CRITERIO LIMITANTE GENERACIÓN: Indica el criterio o los criterios limitantes del valor de la
capacidad de acceso total para instalaciones de generación (MGES o MPE) pudiendo corresponder
a la capacidad estática nodal (“E_Nudo”); la capacidad estática zonal (“E_Zona”); la capacidad
dinámica nodal (“D_Nudo”); la capacidad dinámica zonal (“D_Zona) o la capacidad por criterio
de potencia de cortocircuito (“WSCR”)      ● CRITERIO LIMITANTE ALMACENAMIENTO: Indica el
criterio o los criterios limitantes del valor de la capacidad de acceso total para
instalaciones de de almacanmiento stand-alone (MGES o MPE) pudiendo corresponder a la
capacidad estática nodal (“E_Nudo”); la capacidad estática zonal (“E_Zona”); la capacidad
dinámica nodal (“D_Nudo”); la capacidad dinámica zonal (“D_Zona) o la capacidad por criterio
de potencia de cortocircuito (“WSCR”)

●       Limitación por Posición: Valor máximo de capacidad otorgable por posición de la red de
transporte para instalaciones de generación y de almacenamiento en el Sistema Eléctrico
Peninsular Español (SEPE), de acuerdo a lo establecido en el apartado 4.2.2. de las ED, siendo
estos límites de:         - Nivel de tensión de 400 kV en el SEPE: 600 MW.         - Nivel de
tensión de 220 kV en el SEPE: 400 MW. Los valores de potencia máxima por posición regulados en
este apartado podrán ser excepcionalmente superados siempre que no se comprometa la seguridad
del sistema.      ●   Capacidad máxima otorgable en el nudo: Indicación a nivel de nudo de la
capacidad máxima por posición otorgable, considerando el número de posiciones existentes y
planificada en la RdT multiplicado por el valor máximo por posición por nivel de tensión en
SEPE.     ●   ¿Existe limitación por posición?: Se indica Sí cuando se ha superado el valor
máximo por posición otorgado.     ●   Margen MGES: Margen de capacidad de acceso para
generación de tipo MGES considerando el valor de capacidad ya otorgado en el nudo.     ●
Margen MPE: Margen de capacidad de acceso para generación de tipo MGES considerando el valor
de capacidad ya otorgado en el nudo.

CAPACIDAD DE ACCESO NO DISPONIBLE PARA SOLICITUDES A LA RED DE TRANSPORTE Y ACEPTABILIDADES

● CAPACIDAD DE ACCESO NO DISPONIBLE GENERACIÓN MGES: Valor de capacidad de acceso en el nudo
para instalaciones de generación de tipo MGES que, resultando de aplicar la totalidad de los
criterios definidos en las ED, no está disponible para solicitudes de acceso y conexión de
generación en la red de transporte o para solicitudes de aceptabilidad debido a alguno de los
motivos indicados en la columna Motivo capacidad no disponible.      ● CAPACIDAD DE ACCESO NO
DISPONIBLE GENERACIÓN MPE: Valor de capacidad de acceso en el nudo para instalaciones de
generación de tipo MPE que, resultando de aplicar la totalidad de los criterios definidos en
las ED, no está disponible para solicitudes de acceso y conexión de generación en la red de
transporte o para solicitudes de aceptabilidad debido a alguno de los motivos indicados en la
columna Motivo capacidad no disponible.      ● CAPACIDAD DE ACCESO NO DISPONIBLE
ALMACENAMIENTO MGES: Valor de capacidad de acceso en el nudo para instalaciones de
almacenamiento stand-alone de tipo MGES que, resultando de aplicar la totalidad de los
criterios definidos en las ED, no está disponible para solicitudes de acceso y conexión de
generación en la red de transporte o para solicitudes de aceptabilidad debido a alguno de los
motivos indicados en la columna Motivo capacidad no disponible.      ● CAPACIDAD DE ACCESO NO
DISPONIBLE ALMACENAMIENTO MPE: Valor de capacidad de accesoen el nudo para instalaciones de
generación de tipo MPE que, resultando de aplicar la totalidad de los criterios definidos en
las ED, no está disponible para solicitudes de acceso y conexión de generación en la red de
transporte o para solicitudes de aceptabilidad debido a alguno de los motivos indicados en la
columna Motivo capacidad no disponible.      ● MOTIVO CAPACIDAD NO DISPONIBLE: Indica mediante
categorías los motivos por los que la capacidad de acceso indicada en la columna anterior no
está disponible para solicitudes de acceso y conexión a la red de transporte o para
solicitudes de aceptabilidad . Las categorías son:                - Sin posible conex. Indica
que en ese nudo no existe posibilidad de conexión por no existir posiciones de generación en
la red de transporte ni posiciones de conexión a la red de distribución. No obstante, cuando
en el nudo existan posiciones de consumo se entenderá que dicha capacidad sí está disponible
para generación conectada en dicha posición de consumo.                - Posible concurso.
Cuando el nudo cumpla las condiciones para la celebración de un concurso de capacidad de
acuerdo con lo establecido en el Capítulo V del RD 1183/2020, y así haya sido comunicado al
Ministerio para la Transición Ecológica y Reto Demográfico mediante un informe mensual del
Operador del Sistema, sin perjuicio de que todavía no se haya incluido el nudo en una
resolución.                - Concurso por resolución SEE. Cuando el nudo haya sido incluido en
una resolución de la Secretaría de Estado de Energía indicando el interés en que se celebre un
concurso de capacidad en ese nudo, o ya haya sido celebrado de acuerdo con lo establecido en
el Capítulo V del RD 1183/2020.                - Margen zonal reservado concurso/posible
concurso. Cuando el nudo pertenece a una bolsa que contiene un nudo categorizado como "Posible
concurso" o "Concurso por resolución SEE".                - Nudo de Transición Justa. Los
Nudos de Transición Justa (NTJ) son los recogidos en el listado del Anexo del RDL 23/2020, y
estarán sujetos a otros mecanismos de otorgamiento de la capacidad de acceso.                -
Margen zonal reservado Nudo Transición Justa. Cuando un nudo pertenece a una bolsa que
contiene un nudo categorizado como "Nudo Transición Justa".                - Limitación por
posición. Cuando en un nudo se ha superado el valor máximo de capacidad por posición
establecido en el apartado 4.2.2. establecido en las ED.

CAPACIDAD DE ACCESO DISPONIBLE PARA SOLICITUDES A LA RED DE TRANSPORTE Y ACEPTABILIDADES

● CAPACIDAD DE ACCESO DISPONIBLE GENERACIÓN MGES RdT o MPE con compensador síncrono RdT [MW]:
Valor de capacidad de acceso disponible para solicitudes de acceso y conexión de instalaciones
de generación de tipo MGES o MPE con compensador síncrono y con conexión directa a la RdT.
Este valor corresponderá al mínimo de los márgenes no ocupados calculados según los criterios
estático generación y dinámico, tal como se establece en las ED, y mostrados en las secciones
correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO DISPONIBLE GENERACIÓN MPE RdT [MW]:
Valor de capacidad de acceso disponible para solicitudes de acceso y conexión de instalaciones
de generación de tipo MPE con conexión directa a la RdT. Este valor corresponderá al mínimo de
los márgenes no ocupados calculados según los criterios de potencia de cortocircuito, estático
generación y dinámico, tal como se establece en las ED, y mostrados en las secciones
correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO DISPONIBLE GENERACIÓN MGES O MPE NO
CONECTADO AL PRIMER NIVEL DE TRANFORMACIÓN RdD O MPE CON COMPENSADOR SÍNCRONO[MW]: Valor de
capacidad de acceso disponible para solicitudes de aceptabilidad de instalaciones de
generación de tipo MGES conectados a la RdD, solicitudes de aceptabilidad de instalaciones de
generación de tipo de MPE no conectados al primer nivel de tranformación de la RdD o
solicitudes de aceptabilidad de instalaciones de generación de tipo de MPE con compensador
síncrono conectados a la RdD . Este valor corresponderá al mínimo de los márgenes no ocupados
calculados según los criterios estático generación y dinámico, tal como se establece en las
ED, y mostrados en las secciones correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO
DISPONIBLE GENERACIÓN MPE RdD [MW]: Valor de capacidad de acceso disponible para solicitudes
de aceptabilidad  de instalaciones de generación de tipo MPE conectados a la RdD. Este valor
corresponderá al mínimo de los márgenes no ocupados calculados según los criterios de potencia
de cortocircuito, estático generación y dinámico, tal como se establece en las ED, y mostrados
en las secciones correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO DISPONIBLE
ALMACENAMIENTO MGES RdT o MPE con compensador síncrono RdT [MW]: Valor de capacidad de acceso
disponible para solicitudes de acceso y conexión de instalaciones de almacenamiento stand-
alone de tipo MGES o MPE con compensador síncrono y con conexión directa a la RdT. Este valor
corresponderá al mínimo de los márgenes no ocupados calculados según los criterios estático
almacenamiento y dinámico, tal como se establece en las ED, y mostrados en las secciones
correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO DISPONIBLE ALMACENAMIENTO MPE RdT
[MW]: Valor de capacidad de acceso disponible para solicitudes de acceso y conexión de
instalaciones de almacenamiento de tipo MPE con conexión directa a la RdT. Este valor
corresponderá al mínimo de los márgenes no ocupados calculados según los criterios de potencia
de cortocircuito, estático almacenamiento y dinámico, tal como se establece en las ED, y
mostrados en las secciones correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO
DISPONIBLE ALMACENAMIENTO MGES O MPE NO CONECTADO AL PRIMER NIVEL DE TRANFORMACIÓN RdD O MPE
CON COMPENSADOR SÍNCRONO[MW]: Valor de capacidad de acceso disponible para solicitudes de
aceptabilidad de instalaciones de almacenamiento stand-alone de tipo MGES conectados a la RdD,
solicitudes de aceptabilidad de instalaciones de almacenamiento stand-alone de tipo de MPE no
conectados al primer nivel de tranformación de la RdD o solicitudes de aceptabilidad de
instalaciones de almacenamiento stand-alone de tipo de MPE con compensador síncrono conectados
a la RdD . Este valor corresponderá al mínimo de los márgenes no ocupados calculados según los
criterios estático almacenamiento y dinámico, tal como se establece en las ED, y mostrados en
las secciones correspondientes de esta tabla.      ● CAPACIDAD DE ACCESO DISPONIBLE
ALMACENAMIENTO MPE RdD [MW]: Valor de capacidad de acceso disponible para solicitudes de
aceptabilidad  de instalaciones de almacenamiento stand-alone de tipo MPE conectados a la RdD.
Este valor corresponderá al mínimo de los márgenes no ocupados calculados según los criterios
de potencia de cortocircuito, estático almacenamiento y dinámico, tal como se establece en las
ED, y mostrados en las secciones correspondientes de esta tabla.

CAPACIDAD DE ACCESO LIBERADA PARA SOLICITUDES DE AUTOCONSUMO SEGÚN  REAL DECRETO-LEY 7/2026

● CAPACIDAD DE ACCESO LIBERADA PARA MGES [MW]: Capacidad de acceso liberada en nudos de
concurso para solicitudes de autoconsumo que incluyan MGES según lo previsto en el RDL 7/2026.
● CAPACIDAD DE ACCESO LIBERADA PARA MPE [MW]: Capacidad de acceso liberada en nudos de
concurso para solicitudes de autoconsumo que incluyan MPE según lo previsto en el RDL 7/2026.
● CAPACIDAD DE ACCESO OTORGADA PARA MGES [MW]: Capacidad de acceso otorgada para MPE en
régimen de autoconsumo según lo previsto en el RDL 7/2026      ● CAPACIDAD DE ACCESO OTORGADA
PARA MPE [MW]: Capacidad de acceso otorgada para MGES en régimen de autoconsumo según lo
previsto en el RDL 7/2025.      ● CAPACIDAD DE ACCESO DISPONIBLE  PARA MGES [MW]: Capacidad de
acceso disponible para solicitudes de autoconsumo que incluyan MGES según lo previsto en el
RDL 7/2026. Se calcula como la capacidad de acceso liberada menos la otorgada.      ●
CAPACIDAD DE ACCESO DISPONIBLE  PARA MPE[MW]: Capacidad de acceso disponible para solicitudes
de autoconsumo que incluyan MPE según lo previsto en el RDL 7/2026. Se calcula como la
capacidad de acceso liberada menos la otorgada.

MOTIVO DE RESERVA DE CAPACIDAD DE ACCESO EN EL NUDO:

Indica si la capacidad de acceso disponible en el nudo está reservada para concurso, posible
concurso o NTJ.

NORMATIVA ESPECÍFICA REGULADORA DE LA CONCENSIÓN DE LA CAPACIDAD DE ACCESO:

Se indica el conjunto de normativa específica que regula la concesión de la capacidad de
acceso en aquellos nudos de la red de transporte en los cuales el otorgamiento de la capacidad
de acceso se rige por otros mecanismos diferentes al procedimiento general establecido en el
RD 1183/2020.

## Muestra de la hoja «Zonas» del mismo fichero

```
Relación de Nudos que conforman las zonas

Criterio | Identificador Zona | Denominación nudos que conforman las zonas | Capacidad zonal (MW) | Margen zonal (MW)
WSCR | W01_SEPE_BIN | SAN MIGUEL DE SALINAS 220, SAN MIGUEL DE SALINAS (SAN MIGUEL DE SALINAS B) 220 | 243 | 225
WSCR | W02_SEPE_BIN | NUEVA ESCOMBRERAS 400, NUEVA ESCOMBRERAS (NUEVA ESCOMBRERAS B) 400 | 370 | 370
WSCR | W03_SEPE_BIN | BEGUES 220, BEGUES (BEGUES B) 220 | 919 | 884
WSCR | W04_SEPE_BIN | CAN JARDI 220, CAN JARDI (CAN JARDI B) 220 | 941 | 855
WSCR | W05_SEPE_BIN | COSLADA 220, COSLADA (COSLADA B) 220 | 1080 | 1080
```
