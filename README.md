# grid-core

Motor de datos del sistema eléctrico español: capacidad de acceso a la red,
cruzada con el territorio y con la normativa de cada comunidad autónoma.

## El problema

Para saber si un terreno sirve para un proyecto renovable hay que responder a
tres preguntas a la vez: cuánta capacidad libre queda en el nudo más cercano,
qué hay construido en ese suelo y qué permite la comunidad autónoma. Las tres
respuestas son públicas. Ninguna es fácil de obtener.

Cada distribuidora publica su capacidad en su propio portal, con su propio
formato, y lo cambia sin avisar: unas dan CSV, otras XLSX, algunas solo el mes
corriente y el histórico en otro sitio. El catastro va por libre, en GML y por
municipio. Y la normativa autonómica está en diecisiete boletines distintos.

## Qué hace

- **Ingesta mensual** de lo que publican las distribuidoras y el operador del
  sistema, con la procedencia guardada: de qué fichero, de qué fecha y de qué
  descarga sale cada fila.
- **Normalización** sobre PostGIS: nudos, enlaces, tensión y capacidad por
  servicio (generación y demanda), con histórico por periodo.
- **Cruce territorial** con el catastro, para saber qué superficie hay
  realmente disponible y no fiarse del dato declarado.
- **Capa normativa** por comunidad autónoma: qué tramitación aplica, qué plazos
  y qué condiciones descartan un emplazamiento antes incluso de mirar la red.
- **Conector MCP**, para que un agente pueda preguntar por un nudo, un municipio
  o un emplazamiento en lenguaje natural.

## Lo que no encontrarás aquí

**Los datos.** El repositorio trae el motor, no la base cargada: las descargas
de las distribuidoras y del catastro están fuera del control de versiones a
propósito. Cada fuente tiene su propia licencia y sus condiciones de
redistribución, y algunas permiten explotar el dato transformado pero prohíben
volver a publicar el original.

Los ficheros de `tests/fixtures/` son extractos transformados: conservan la
estructura y las áreas para que los tests midan lo que tienen que medir, pero
las coordenadas están trasladadas y las referencias son ficticias.

## Puesta en marcha

Necesita Python 3.11+ y PostgreSQL con PostGIS.

```bash
docker compose up -d          # levanta PostGIS
uv sync                       # o: pip install -e .
python -m grid_core.esquema   # crea el esquema
```

La ingesta se lanza por fuente y periodo; `--solo-validar` hace la pasada en
seco, sin escribir, que es la forma sensata de probar una fuente nueva.

## Tests

```bash
pytest
```

Los tests que tocan geometría necesitan la base levantada: comparan el área que
calcula PostGIS sobre el GML con la que debería salir.

## Licencia

El código, MIT.

Los datos que descargues con él, no: cada fuente mantiene la suya, y algunas
distinguen entre explotar el dato y redistribuirlo. Revísalas antes de publicar
nada derivado.

Hecho en [Gestnova](https://gestnova.eu).
