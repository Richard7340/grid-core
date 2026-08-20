# Runbook — Volcado nacional (catastro + capas) y dato bajo demanda

> Operación de DÍAS. Se lanza en la torre (donde vive todo 24/7), desatendida pero
> **vigilada**, y solo tras pasar las puertas. Este runbook se sigue paso a paso; no se
> improvisa sobre producción.

## 0. Filosofía: grueso + bajo demanda

Dos caras del mismo sistema, no una alternativa:

1. **Volcado grueso** (este runbook): tener en casa el catastro y las capas del territorio
   común para que el cruce sea local e instantáneo. Es lo que se hace una vez y se refresca
   con el ciclo mensual.
2. **Dato bajo demanda** (sección 6): cuando pidan una parcela o una zona que **no** está en
   la base, o que se quiere fresca al minuto, se saca EN VIVO del proveedor oficial por
   internet, a través del conector que ya está montado (`ficha_de_parcela`, exacto contra la
   Sede del Catastro). El grueso hace rápido lo común; el bajo demanda no deja hueco.

## 1. Puertas antes de lanzar (gates)

Ninguna se salta.

- [ ] **G1 — Verde de la validación del pipeline de capas.** WFS + ArcGIS REST probados
  contra muestra, CRS 4326 confirmado servidor a servidor, hueco de ArcGIS cerrado si lo
  había. Sin esto, la Pieza B (capas) NO arranca. (La Pieza A, catastro, no depende de esto.)
- [ ] **G2 — Dónde cae el dato en disco.** La torre tiene ~42 GB libres en `/` (90%) y
  ~96 GB en `/datos`. Catastro nacional ~12 GB estimado.
  - Verificar dónde escribe el PostGIS de Docker: `docker inspect <contenedor_pg> | grep -i source`
    y `df -h / /datos`. Si el volumen vive en `/`, decidir mover a `/datos` antes de lanzar.
- [ ] **G3 — Copia de seguridad de la tabla que se va a reescribir.** `--rehacer` reescribe
  las ~1.016.399 filas de `catastro.edificio` EN SU SITIO (upsert). Es reversible solo si hay
  de dónde volver. Antes del `--rehacer` masivo: `pg_dump -t catastro.edificio` a `/datos`
  (o snapshot de la tabla). Si el disco no da para el dump entero, al menos dejar constancia
  del `sha`/fecha del estado previo. **Irreversible → hacerlo reversible primero.**
- [ ] **G4 — `flock` + `timeout` en el proceso.** Para no solaparse con el cron mensual
  (días 5/10/15; hoy no coincide, pero se blinda igual) ni consigo mismo.
- [ ] **G5 — Umbral de disco de parada.** Definido con papá: **parar si el volumen de la base
  baja de ~10 GB libres.** Vigilar con `hardware_sense_disk` o `watch -n60 df -h`.

## 2. Pieza A — Recarga de catastro con la fórmula nueva

**Por qué:** el millón de edificios está cargado con la fórmula vieja (perdía partes y sumaba
patios). El fix `9df17ca` corrige la geometría; hay que re-ingerir para propagarlo.

**Comando (verificado en `src/grid_core/comandos/catastro.py` + `cli.py`):**

```bash
# Una provincia (prueba de fórmula):
grid catastro --provincia 03 --rehacer

# España entera, reanudable:
grid catastro --todas --rehacer

# Reanudar desde una provincia (si se cortó):
grid catastro --todas --rehacer --desde <codigo_2_digitos>
```

**Trampas (confirmadas en código):**

- **`--rehacer` OBLIGATORIO.** `_ya_cargado` mira si el municipio tiene UNA fila
  (`SELECT 1 ... LIMIT 1`). Como el millón ya está, sin `--rehacer` se salta España entera
  y dice "completado" sin corregir nada. **Falso verde.**
- **Reanudación por `cargado_en`.** El upsert pone `cargado_en = now()` en cada fila tocada.
  `min(cargado_en) > <timestamp de arranque>` = "ya lleva fórmula nueva". Con eso se sabe qué
  entró y por dónde retomar (`--desde`). `_ya_cargado` NO distingue vieja de nueva, así que
  con `--rehacer` no hay salto automático: la reanudación es manual, por provincia.
- **Recarga a medias PEOR que no recargar** (unos municipios corregidos, otros no,
  indistinguible por fuera). Si se corta: **dejar escrito qué provincias entraron** (query de
  `cargado_en` por provincia) antes de parar.

**Orden:**

1. Las **4 provincias ya cargadas** con `--rehacer`, una a una.
2. **Verificar con la sonda** (sección 4) que las parcelas ancla se MUEVEN del valor viejo al
   oficial. Si no se mueven → la fórmula no está propagando; PARAR y revisar, no seguir.
3. Solo si la sonda pasa: `grid catastro --todas --rehacer` para las 48 restantes
   (o `--desde` la primera pendiente).

## 3. Pieza B — Descarga de capas (~800)

**Solo tras G1.** Motor: `capas/descarga_geom.py::descargar_capa()` (WFS por recuadros) y el
camino ArcGIS REST que valide/añada la integradora.

- Por servicio, respetando el rate-limit (`espera`, es servicio público).
- **Una capa con recuadros fallidos NO se da por completa** (`ResumenDescarga.completa` es
  False si hay incidencias): esas zonas quedan sin cribar y hay que reintentarlas.
- **CRS por servicio.** No fiarse del `srsName`: verificar que las coords caen dentro de
  España (lon∈[-19,5], lat∈[27,44]) y no son metros UTM. Un servidor que miente en el CRS
  mete geometría mal sin avisar.

## 4. Verificación final — sonda de las 17 parcelas

Tras la recarga de catastro, las parcelas contrastadas deben estar en su valor OFICIAL, no
el viejo. 5 casos ancla (refcat: viejo → oficial):

| refcat | viejo (m²) | oficial (m²) |
|---|---|---|
| 6293101YH4669S | 21.808,92 | 31.251,10 |
| 004560100XG02D | 56.715,36 | 109.718,47 |
| 03002A05200039 | 8.894,86 | 18.234,27 |
| 1878307YH0317F (patios) | 22.331,31 | 17.948,43 |
| 8718213YH0481H (patios) | 10.588,62 | 9.905,95 |

(Referencias completas en las fixtures del commit `9df17ca`.) Los dos últimos BAJAN: son los
que tenían patios de luces contados de más. Si un ancla no se mueve, la recarga de esa zona
no surtió efecto: investigar antes de dar el volcado por bueno.

## 5. Vigilancia durante el proceso

- Disco: parar a ~10 GB libres (G5).
- Log del proceso a fichero; revisar `fallidos` (municipios/capas que no entraron).
- El servicio 24/7 (`grid-core-api`) sigue vivo mientras tanto; la recarga no lo toca.
- Runbook de organismo: sesión SSH login sana antes de tocar la torre; **nunca** reiniciar
  servicios `--user` desde el bridge.

## 6. Dato bajo demanda (la otra cara, a futuro)

Cuando falte una parcela/zona o se quiera fresca:

- **Ya montado:** el conector expone `ficha_de_parcela` (exacto m² a m² contra la Sede del
  Catastro, OVC) y `evaluar_punto`. Eso es una llamada en vivo al proveedor oficial por
  internet, a través de la API/MCP que ya corre 24/7.
- **Diseño:** el grueso resuelve lo común (cruce local, instantáneo); el bajo demanda cubre
  lo que no está en casa sin bloquear al usuario. Para emitir un informe SIEMPRE se
  reconfirma contra la fuente oficial en ese momento (el dato manda en origen).
- **Pendiente (fase 2):** cachear la respuesta bajo demanda en la base (con su `descargado_en`)
  para no repetir la llamada, y exponer la descarga puntual de una parcela como tool del
  conector (traer solo esa referencia, no la provincia entera).

## 7. Qué queda anotado tras cada ejecución

- Provincias que entraron con fórmula nueva (query de `cargado_en`).
- Capas completas vs con incidencias.
- Disco libre al terminar.
- Resultado de la sonda (las 17 parcelas).
