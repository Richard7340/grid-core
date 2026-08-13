# grid-core — Diseño

**Fecha**: 2026-08-13
**Autores**: Ricardo Izquierdo Luengo (visión y decisiones) · Aurora (diseño)
**Estado**: aprobado en conversación, pendiente de revisión escrita

---

## 1. Qué es esto

Una plataforma que acompaña una infraestructura energética durante toda su vida:
desde detectar que existe la oportunidad (hay red, hay suelo, no hay impedimentos)
hasta gestionar el día a día de su desarrollo, construcción y operación.

Se vende como **módulo contratable del webOS de GestNova**. Un workspace lo activa
y todos sus miembros pasan a tener, cada uno con su propio agente, control real
sobre sus nudos, sus oportunidades y su cartera.

No es un GIS. Es una máquina de decidir: la diferencia entre *"aquí hay 40 MW libres"*
y *"aquí hay un proyecto con TIR del 11,2% y estas tres pegas"*.

## 2. De dónde partimos (verificado el 2026-08-13)

Tres motores existen ya, construidos, y no se hablan entre ellos.

**Dato de red** — `torre:~/Desktop/THE_CODEX_MAX_MIN/renovables/02_modulos/capacidad_REE/`
- master JSON v2.2 (26 MB): **5.725 subestaciones de distribución + 937 nudos de transporte**, vinculados entre sí
- distribuidoras presentes: i-DE 3.030, e-distribución 1.837, UFD 680, Viesgo 177
- capacidad separada en RdD y RdT, con disponible / ocupada / comprometida / solicitudes pendientes
- catalogación ambiental CORINE al 100% (tipo de suelo, viabilidad, mosaico de usos)
- bloque `urbanistico` creado y **vacío: 0 de 5.725**
- parsers REE y distribuidoras, consolidador, comparativa mes contra mes, informes Excel y Markdown,
  filtrador por tecnología (PV, WIND, BESS, híbrido, CPD, H2, industria), visor Streamlit/folium
- **un solo periodo cargado: 2025-12**. La descarga es manual.
- huecos de calidad medidos: **29 subestaciones sin coordenadas WGS84** (0,5%), **3.888 sin CCAA**
  > **Corrección (2026-08-13, tras la migración real).** El primer diagnóstico dijo 829 sin
  > coordenadas. Era un error de lectura: 829 es el número de registros con
  > `ambiental.coordenadas_wgs84` vacío, pero la coordenada buena vive en `ubicacion.wgs84`,
  > que solo falta en 29. El propio `metadata` del master lo declaraba
  > (`subestaciones_con_wgs84: 5696` de 5.725). El módulo de la torre ya había cerrado
  > ese agujero. Se corrige aquí para que nadie vuelva a dar por buena la cifra vieja.

**Capas y afecciones** — `torre:.../gis_qgis/` + `tools/mcp_bridge/namespaces/geo.py`
- 11 herramientas MCP: afecciones punto a punto y en lote, catastro, WFS, buffers, conversión
- catálogo de fuentes oficiales: nacional (MITECO, IGN, Catastro, SIOSE) + las 17 CCAA
- jerarquía ya esbozada: bloqueantes / condicionantes altos / medios / informativos
- **QGIS instalado en la torre** (`/usr/bin/qgis`, `/usr/bin/qgis_process`)

**Motor financiero** — `Mac:~/Documents/New project/asset-finance-modeler/`
- módulo de infraestructuras completo: presets de solar FV, BESS, eólica, H2, biometano, datacenter
- project finance real: DSRA, cash sweep, dimensionado de deuda, incentivos, impuestos
- LCOE, LCOS, IRR, curvas de degradación, sensibilidades, dashboards
- 498 tests, 56 herramientas MCP

**Producto visual** — webOS de GestNova (`livekit-voice-platform-clean`)
- app de mapas con ~66 capacidades de agente: CAD editable, DXF/DWG/SHP/KML, cotas, planos A0–A4, 3D
- workspaces con aislamiento, VDR con estructura de carpetas por proyecto, billing
- las capacidades del agente se encienden según lo que el workspace tiene disponible

Lo que falta no es construir tres sistemas. Es **el sistema nervioso que los una**,
más las piezas concretas que nunca existieron.

## 3. Decisiones tomadas

| Decisión | Elegido | Motivo |
|---|---|---|
| Dónde vive cada cosa | Torre = motor de datos y análisis pesado. webOS = producto de cara al cliente. | Soberanía del dato, coste cloud cero para lo pesado, aprovecha las dos mitades ya construidas. |
| Dónde vive el código | **Repo propio `grid-core`**, fuera de THE_CODEX_MAX_MIN | Es vendible y auditable. No puede estar enterrado dentro del organismo personal de Aurora y del sistema de trading. |
| Almacenamiento | **PostGIS**, no el JSON de 26 MB | Con histórico mensual el JSON no escala, y no puede responder preguntas espaciales, que son justo las del negocio. QGIS y la API lo leen nativo. |
| Entregable mensual | Radar + informe archivado + mapa actualizado | Enterarse el primero es la ventaja competitiva. |
| Fuentes | Las 5 grandes primero, pequeñas como plugins | Cobertura alta con esfuerzo acotado; las pequeñas se añaden cuando una zona interesa, sin tocar el motor. |
| Urbanístico | **Bajo demanda**, no catálogo masivo | Ver el suelo en el mapa es gratis (WMS). Catalogar punto a punto 5.725 nudos contra 17 IDEs es semanas de trabajo para dato que casi nunca se mira. |
| Parcelas | Catastro como base + proveedores que aporten ofertas | Cero riesgo legal, disponible desde el primer día. **Nada de scraping de portales**: incumple términos, es frágil y traslada el riesgo al cliente. |
| Facturación | Fuera de alcance aquí | Se deja el módulo habilitable por workspace en backend. Tarifas y Stripe se cierran en la sesión del webOS. |

## 4. Arquitectura

Cuatro piezas, cada una con un trabajo y una sola forma de hablar con las demás.

```
                       ┌──────────────────────────────┐
   fuentes oficiales → │  grid-core (torre)           │
   REE · 5 distribuid. │  ingest → store → enrich     │
   IDEs · catastro     │        → analyze → report    │
   proveedores parcelas│  ┌────────────────────────┐  │
                       │  │      PostGIS           │  │
                       │  │  fuente única de verdad│  │
                       │  └────────────────────────┘  │
                       │            api/              │
                       └───┬─────────┬─────────┬──────┘
                           │         │         │
                    QGIS (torre)  webOS    asset-finance-
                    trabajo       producto  modeler
                    técnico       cliente   TIR/LCOE/DSCR
```

**`grid-core`** (Python, torre) — la fuente única de verdad
- `ingest/` un conector por fuente. Cada uno: descubre el fichero del mes, descarga, normaliza, valida.
  Si una fuente cambia o cae, cae **solo** ese conector y se avisa.
- `store/` PostGIS. Histórico inmutable por periodo.
- `enrich/` ambiental, urbanístico bajo demanda, catastro, parcelas.
- `analyze/` diff mensual, filtro por tecnología, trazado de línea con distancia real y coste, scoring.
- `api/` la única puerta de salida. Todos los consumidores entran por aquí.
- `report/` prefactibilidad y Opportunity Notice.

**QGIS** (torre) — mesa de trabajo técnica, conectada a PostGIS como capa viva, sin exportaciones.

**webOS** (cloud) — lo que ve el cliente. Consume la API, nunca toca el dato crudo.

**asset-finance-modeler** — recibe los inputs de cada oportunidad y devuelve el veredicto financiero.

## 5. Modelo de datos: tres niveles

**Global** — la red de España. Una sola copia, la misma para todos. Nadie la posee, todos la leen.

**Workspace** — proyectos, VDR, evaluaciones, cartera, criterios de radar del grupo.
Compartido entre los miembros de esa empresa o grupo. Aislado del resto por `workspace_id` + RLS.
Esto es lo que permite tener dos fondos competidores en la misma plataforma.

**Usuario** — su agente, sus criterios personales, sus borradores.

El módulo se contrata a nivel workspace, y eso **enciende las capacidades en el agente de cada miembro**:
consultar capacidad de red, lanzar una prefactibilidad, archivar en la VDR del proyecto.
Sin módulo, esas herramientas ni le aparecen.

### Esquema PostGIS (inicial)

```
red.nudo_rdt          id, nombre, tension_kv, geom, nudo_cero, limitado_scc
red.subestacion       id, distribuidora, codigo, nombre, tension_kv,
                      municipio, provincia, ccaa, geom, nudo_rdt_id
red.capacidad         entidad_id, entidad_tipo(rdt|rdd), periodo, servicio(gen|dem),
                      disponible_mw, ocupada_mw, comprometida_mw, pendientes_mw,
                      carga_id          -- PK compuesta, INMUTABLE
red.carga             id, fuente, periodo, fichero, sha256, filas, estado,
                      incidencias, cargado_en   -- auditoría de cada ingesta

enriq.ambiental       entidad_id, fecha, tipo_suelo, codigo_corine, viable, restricciones[]
enriq.urbanistico     entidad_id, fecha, clasificacion, uso, plan, distancia_nucleo_m
enriq.restriccion     entidad_id, capa, severidad, distancia_m, detalle, fecha

catastro.parcela      refcat, geom, superficie_m2, uso, municipio
mercado.oferta        id, parcela_refcat, proveedor, precio_eur, precio_eur_m2,
                      fecha_alta, fecha_baja, url

ws.criterio           workspace_id, nombre, tecnologia, mw_min, ambito, activo
ws.oportunidad        workspace_id, entidad_id, periodo, score, estado, prefactibilidad_id
ws.prefactibilidad    id, workspace_id, entidad_id, fecha, tecnologia, mw,
                      veredicto, bloqueantes[], condicionantes[], costes,
                      escenario_financiero_id, informe_path
ws.proyecto           workspace_id, nombre, tecnologia, mw, geom, fase, estado_tramitacion
ws.hito               proyecto_id, tipo, fecha_prevista, fecha_real, estado
```

Todas las tablas `ws.*` llevan RLS por `workspace_id`.

## 6. Las restricciones, ordenadas por lo que de verdad importa

No por temática, sino por si matan el proyecto o solo lo encarecen.

**Bloqueante** — Red Natura 2000, espacios naturales protegidos, dominio público hidráulico,
montes de utilidad pública.

**Condicionante alto** — zona inundable · vías pecuarias · servidumbre de carretera ·
servidumbre ferroviaria · **gasoductos y red de hidrocarburos** · **líneas eléctricas existentes y
sus servidumbres de vuelo** · **yacimientos arqueológicos** · patrimonio y BIC ·
servidumbres aeronáuticas · **servidumbres militares y zonas de interés para la defensa**.

**Condicionante medio** — pendiente del terreno, distancia a núcleo urbano, orientación.

**Informativo** — catastro, usos del suelo, planeamiento en tramitación.

Esta jerarquía formaliza la que ya estaba esbozada en `config/fuentes_gis_españa.json`.

### El catálogo es declarativo, no código

Cada restricción se declara en configuración con: nombre, severidad, fuente (WMS/WFS/fichero),
capa, radio de búsqueda y cómo interpretar la respuesta. **Añadir una restricción nueva es añadir
una entrada, no tocar el motor.** Esto es lo que permite que el catálogo crezca con la experiencia
real de cada prefactibilidad sin volverse un problema de mantenimiento.

Consecuencia: el catálogo inicial no pretende ser exhaustivo. Crece.

### Advertencia sobre cobertura: no todas las capas son iguales de fiables

Dos casos que hay que declarar en el informe en lugar de fingir cobertura completa:

- **Arqueología**: es competencia autonómica y la calidad es muy desigual. Además, algunos
  catálogos **no publican la localización exacta de los yacimientos precisamente para protegerlos**.
  Que la consulta salga limpia no significa que no haya nada. La prefactibilidad debe decir
  "sin afección conocida en fuentes públicas", nunca "sin afección".
- **Gasoductos y red de hidrocarburos**: no está verificado que exista un servicio público
  consultable con la precisión necesaria. Si no lo hay, se declara como capa de verificación manual
  en lugar de dar un falso negativo automático.

Toda restricción lleva en el informe **su fuente y su fecha de consulta**. Una prefactibilidad que
no dice de dónde saca cada cosa no es auditable, y a un fondo hay que poder enseñarle el origen.

## 7. El flujo de cada mes

1. El cron despierta y cada conector va a buscar su fichero.
2. Descarga, normaliza y **valida**: esquema, rangos, y número de registros contra el mes anterior.
   Si i-DE pasa de 3.030 a 200 subestaciones, eso no es un dato: es una web rota. Se rechaza y se avisa.
3. Entra como periodo nuevo. **El histórico no se toca nunca.**
4. **Diff** contra el mes anterior: qué abre, qué cierra, qué se está llenando.
5. Se cruza con los criterios de cada workspace.
6. Solo a los que pasan el filtro se les hace el trabajo caro: urbanístico, catastro, parcelas.
7. Se publica: mapa al día, informe archivado, radar enviado.

**La calidad del dato es ciudadano de primera clase.** Cada carga emite un boletín de salud
(sin coordenadas, sin CCAA, saltos anómalos de capacidad). Un nudo sin coordenadas no existe
para el mapa ni para la prefactibilidad. Esos huecos se arreglan, no se disimulan.

## 8. Prefactibilidad y Opportunity Notice

La prefactibilidad cruza, para un emplazamiento concreto:

- capacidad del nudo (generación o demanda, según tecnología) y su evolución en el histórico
- todas las restricciones, con su severidad y su distancia
- clasificación urbanística del suelo
- parcelas disponibles y su precio
- distancia real de línea hasta el nudo, trazada sobre viales y respetando bloqueantes
- costes asociados: línea, terreno, obra civil, conexión, servidumbres

Ese paquete se entrega al `asset-finance-modeler`, que devuelve TIR, LCOE, DSCR y sensibilidades.
El resultado es un veredicto **razonado**, no un número suelto: qué la hace buena, qué la mata,
y qué haría falta para que saliera.

Salida en tres formatos: capa en el mapa, Excel de trabajo, y PDF profesional presentable a un fondo.

## 9. Fases de entrega

Cada una deja algo en la mano y funcionando, no un trozo de tubería.

**1 · El pulso vuelve a latir**
Repo, PostGIS, migración del master a base de datos con histórico, conectores de REE y las cinco
grandes con validación, puesta al día hasta agosto de 2026, boletín de salud, arreglo de las 29
sin coordenadas, cron mensual.
→ *El dato vivo y al día por primera vez desde diciembre.*

**2 · El radar**
Diff mensual, criterios configurables, aviso con lo que importa, informe archivado.
→ *Enterarse el primero, solo, cada mes.*

**3 · La mesa GIS**
Proyecto QGIS contra PostGIS, capas de restricción cargadas, enriquecimiento bajo demanda,
trazado de línea con distancia real y coste.
→ *Evaluar un nudo con criterio técnico de verdad.*

**4 · Prefactibilidad y Opportunity Notice**
El motor que cruza restricciones y emite el informe técnico, los costes, el enchufe al motor
financiero, y la salida en mapa + Excel + PDF.
→ *Sentarse delante de un fondo con la oportunidad completa y su TIR.*

**5 · El módulo en el webOS**
API consumida por el mapa del cliente, nudos y oportunidades sobre su mapa, radar por workspace,
capacidades encendidas en el agente, habilitación por workspace lista en backend.
→ *Probado y operativo. Solo falta ponerle tarifa.*

**6 · Cartera viva y VDR**
Proyectos en el mapa con su estado de tramitación e hitos, el agente archivando en la estructura
de carpetas de cada proyecto, el día a día del desarrollo.
→ *El ciclo de vida completo, de greenfield a operación.*

**Sobre plazos**: las fases 1 y 2 son las más cortas porque el 80% del motor existe y lo que falta
es el brazo que va a buscar el dato. Las fases 4 y 6 son las gordas. No se dan fechas hasta tener
la fase 1 medida.

**Sobre los planes de implementación**: este spec cubre el programa completo, pero cada fase lleva
su propio plan. El primero cubre **solo la fase 1**. Intentar planificar las seis de una vez sería
planificar sobre incógnitas que solo se resuelven construyendo la primera.

## 10. Riesgos y cosas sin verificar

Se declaran para que nadie las descubra tarde. Ninguna está comprobada a día de hoy.

1. **Los portales pueden haber cambiado** en ocho meses: formato, rutas, o protección anti-bot.
   Se descubre en la fase 1, conector a conector.
2. **Zonas inundables (SNCZI) y montes de utilidad pública de MITECO estaban caídos** en diciembre
   de 2025. Si siguen rotos, se tira de las IDEs autonómicas, que suelen servir lo mismo.
3. **El histórico de enero a agosto de 2026 puede no estar disponible retroactivamente**.
   Si un portal solo publica el mes en curso, el histórico empieza donde empiece.
4. **Condiciones de la API de Idealista desconocidas**. Si se quiere, se verifica y se decide entonces.
   Mientras, catastro y proveedores cubren la necesidad.
5. **Estado de la cadena de facturación del webOS desconocido**. Fuera de alcance de este spec,
   pero condiciona cuándo se puede cobrar el módulo.
6. **Riesgo de colisión con la sesión paralela del webOS**. Se mitiga trabajando en repo propio y
   tocando el webOS solo en el punto de enganche, al final y coordinado.
7. **Fuentes de gasoductos y arqueología sin verificar**. Ver la advertencia de cobertura en §6.
8. **Quinta distribuidora por confirmar**: se asume E-Redes (antigua EDP / Hidrocantábrico) como la
   que falta junto a i-DE, e-distribución, UFD y Viesgo. Es un hecho comprobable, se verifica en la
   fase 1 y se corrige si no es esa.

## 9 bis. Bloques posteriores del programa (acordados 2026-08-13, tras las fases 1-6)

Tres bloques que amplían el sistema una vez el dato de red respira solo. Se documentan aquí
para no perderlos; cada uno llevará su propio spec y su propio plan.

### Bloque E · Señales tempranas de capacidad (PRIORIDAD ALTA)

Detectar capacidad que se libera **antes de que aparezca en el fichero mensual**. Cuando una
capacidad liberada llega al CSV de la distribuidora, ya la ha visto todo el mercado; cuando
aparece la resolución en un boletín oficial, la ve quien estaba mirando.

Qué vigilar: resoluciones de **caducidad de permisos de acceso y conexión**, **ejecución o
devolución de garantías económicas**, renuncias, desistimientos, caducidad de autorizaciones
administrativas, fin de vida útil de instalaciones y concursos de capacidad.

Fuentes: BOE más los **17 boletines autonómicos**, cada uno con su formato. La dificultad real
es separar el grano de mucha paja, no el acceso. Es el bloque con mejor relación valor/esfuerzo
de los tres, porque es información de ventaja, no información de consulta.

### Bloque F · Mercado y curva de precios

Alimenta el veredicto financiero de la fase 4.

- **Histórico horario** (OMIE) y **restricciones técnicas y vertidos** (ESIOS, que exige token
  solicitado por correo, verificado el 2026-08-13).
- **Capture rate por tecnología**: el precio medio del mercado NO es el que cobra una planta.
  Una solar vende cuando hay sol, que es cuando el precio está hundido. Se calcula cruzando
  precio horario con perfil de generación, y es la diferencia entre un modelo creíble y un
  folleto.
- **Vertidos como señal geográfica de saturación**: si en una zona ya se recorta generación
  solar, añadir más solar allí es tirar dinero. Esta es la señal zonal útil, no el precio.

⚠️ **Precisión que condiciona el diseño**: en el mercado peninsular español **el precio es
único para todo el territorio** (con separación de Portugal solo cuando se congestiona la
interconexión). El precio, y por tanto el gas que suele fijar el marginal, **no discrimina
zonas**. Lo que sí es geográfico: demanda firme local, vertidos, y la oportunidad de
**hibridación** (en un nudo con la fotovoltaica saturada, eólica o baterías aprovechan la misma
capacidad de evacuación en horas distintas). Canarias y Baleares van con régimen aparte.

**La curva de precios tiene tres capas y solo dos son datos**: histórico real, curva forward
de mercado (2-3 años, la referencia bancaria) y proyección a largo (año 4 en adelante), que
**es un supuesto, no un dato**. Ninguna API da el precio de 2045. El sistema debe **marcar la
procedencia de cada tramo** y dar sensibilidad sobre el tramo proyectado. Mezclar dato real con
proyección sin distinguirlos hunde la credibilidad ante el primer analista que lo mire.

### Bloque G · Regulación viva

Centinela de BOE y CNMC filtrando por lo que toca (acceso y conexión, capacidad, hibridación,
almacenamiento, peajes, procedimientos de operación), con `aurora-legal` interpretando bajo su
regla de hierro: **no citar una norma sin haber leído el texto oficial en la sesión**.

⚠️ Límite honesto: **las normas casi nunca nombran nudos concretos**. Hablan de tecnologías,
procedimientos, plazos y ámbitos territoriales. El vínculo defendible es "esta resolución afecta
a proyectos de almacenamiento en tramitación en tu comunidad", nunca "afecta a Escucha 220".

## 10 bis. Decisiones aplazadas conscientemente

- **Cómo modelar la capacidad de los nudos de transporte (PENDIENTE, bloquea parte del valor).**
  Descubierto en la migración real: los 937 nudos de REE NO usan el modelo de las distribuidoras
  (disponible / ocupada / comprometida / pendientes). Usan el suyo:
  `capacidad[periodo][servicio]` con `mges_rdt`, `mpe_rdt`, `margen_total`, `otorgada`, `en_curso`
  y `criterio_limitante`, y con el **almacenamiento como servicio de pleno derecho** junto a la
  generación. Hoy esa capacidad **no se carga** y el sistema lo avisa en voz alta en cada migración
  en lugar de dejar un cero engañoso.
  Dos caminos: (a) traducirlo al molde de distribución, que es rápido pero pierde el criterio
  limitante, el WSCR y la distinción entre MGES y MPE; (b) tabla propia `red.capacidad_rdt` que
  respete la semántica de REE. Recomendación: (b), porque el criterio limitante explica *por qué*
  un nudo está cerrado, y porque el almacenamiento con capacidad propia es exactamente lo que
  necesita un proyecto de baterías. Decisión de Riky, que conoce la semántica de REE de primera mano.

- **Supuestos de coste del veredicto financiero**: si se usan los presets del `asset-finance-modeler`
  o los supuestos propios de Riky, que son los que usa en la vida real. Se decide en la fase 4,
  cuando haya oportunidades concretas contra las que contrastar. No bloquea nada antes.
- **Nombre comercial del módulo**.

## 11. Testing

TDD. Test primero, siempre.

- **Conectores**: contra ficheros fixture reales guardados en el repo. Los tests no salen a la red.
- **Validación**: casos que deben ser rechazados (caída brusca de registros, esquema cambiado,
  columnas ausentes, valores fuera de rango).
- **Diff**: periodos sintéticos con aperturas, cierres y llenados conocidos.
- **Espacial**: geometrías sintéticas con distancias calculables a mano.
- **Prefactibilidad**: emplazamientos de prueba con veredicto esperado.
- **Aislamiento**: un workspace no puede leer datos de otro. Test explícito, no confianza.

## 12. Fuera de alcance

- Scraping de portales inmobiliarios.
- Catalogación urbanística masiva de toda España.
- 3D y BIM: ya existe en la app de mapas del webOS.
- Pasarela de pago y tarifas.
- Distribuidoras pequeñas en la fase 1: entran como plugin cuando una zona lo justifique.

## 13. Nombre

`grid-core` es el nombre técnico del repo. El nombre comercial del módulo queda abierto.
