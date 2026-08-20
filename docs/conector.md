# El conector: datos de grid-core para la IA de cada usuario

Objetivo (Riky, 20-ago-2026): que cualquier persona, con su propia IA, pueda consultar
gratis todo lo que sabe grid-core sobre la red eléctrica española y el desarrollo de
proyectos renovables. No solo la ley, sino la **situación real** de la red, los **tiempos
reales** de tramitación (lo que de verdad tardan los proyectos, no solo el plazo legal),
las limitaciones, los criterios financieros, y un dimensionador configurable.

Soberano: corre en la torre, 24/7. **No se expone una API pública a internet** (más
superficie de ataque); se expone una API interna y un MCP.

## Tres capas, cada una con su dueño

```
  IA del usuario (Claude, ChatGPT, ...)
        │  protocolo MCP
        ▼
  ┌─────────────────┐   Capa 3: SERVIDOR MCP
  │  conector MCP   │   tools que la IA puede llamar. Traduce petición de IA
  └────────┬────────┘   a llamada de la API interna. No tiene lógica de datos.
        │  llamada interna (localhost)
        ▼
  ┌─────────────────┐   Capa 2: API INTERNA
  │   grid_core.api │   fachada estable sobre el núcleo. Devuelve dicts
  └────────┬────────┘   serializables (JSON). Bind 127.0.0.1, nunca a internet.
        │  funciones Python
        ▼
  ┌─────────────────┐   Capa 1: NÚCLEO (YA EXISTE, no se reescribe)
  │ analisis/ red/  │   contexto_de, expediente_de, superficie_implantable,
  │ tramitacion/... │   potencia_instalable_mw, camino_hasta_rtb, ...
  └─────────────────┘
```

La regla de oro: **la lógica de datos vive en la capa 1 y solo ahí**. La capa 2 ordena y
serializa; la capa 3 solo traduce protocolo. Así el mismo núcleo sirve al MCP hoy y al
mapa gratuito mañana sin duplicar nada.

## Contrato de la capa 2 (API interna) — v1

Cuatro consultas que cubren la visión. Cada una devuelve un `dict` serializable a JSON, y
**hereda la honestidad del núcleo**: si una capa territorial no se pudo consultar, el
resultado dice "no mirado", nunca "sin restricción" (ver `analisis/contexto.py`).

| Función | Envuelve | Devuelve |
|---|---|---|
| `red_cerca_de(lat, lon, radio_km=5)` | `contexto_de` | nudos y subestaciones del entorno con su capacidad libre (gen/dem/almacenamiento) del periodo más reciente, y el aviso de cobertura |
| `evaluar_punto(lat, lon, tecnologia, potencia_mw)` | `expediente_de` | expediente completo: capacidad, restricciones que tocan, dictamen legal, superficie implantable y potencia instalable |
| `tramitacion_de(comunidad, tecnologia, potencia_mw)` | `camino_hasta_rtb` | camino hasta Ready-to-Build con hitos, plazos y condiciones bloqueantes |
| `ficha_de_parcela(referencia_catastral)` | `catastro` | edificio/cubierta, restricción calculada y superficie aprovechable |

Cada función abre y cierra su conexión o recibe una (`conn=None` como en el resto del
repo). Nada de estado global.

## Contrato de la capa 3 (MCP)

Servidor MCP en Python (SDK oficial `mcp`, transporte stdio para v1). Una tool por función
de la capa 2, con el mismo nombre y parámetros. La tool valida entrada, llama a la API
interna y devuelve el JSON. Descripción de cada tool pensada para que una IA sepa cuándo
usarla. Cero lógica de negocio aquí.

## Reparto de trabajo

- **Capa 2 (API interna)** — faceta dev A. Módulo `src/grid_core/api/consultas.py`, TDD.
  Envuelve el núcleo existente, serializa a dict, preserva los avisos de cobertura. Tests
  contra la base de pruebas.
- **Capa 3 (MCP)** — faceta dev B. Paquete `conector_mcp/` (o `src/grid_core/mcp/`), el
  servidor y las tools. Puede arrancar contra el CONTRATO de la capa 2 (las firmas), con
  un doble de prueba, sin esperar a que A termine.
- **Despliegue + API HTTP interna + coordinación** — yo. FastAPI en 127.0.0.1 sobre la
  capa 2 (para el mapa), servicio systemd/cron en la torre, y el pegamento.

## Lo que NO es v1

Autenticación, cuotas, la interfaz del mapa, el dimensionador con variables configurables
por el usuario. Se construyen después, sobre esta base.
