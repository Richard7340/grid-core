# Dónde vive cada cosa

Escrito porque ya nos costó una vez: el 16 de agosto el cruce de subestaciones contra
Red Natura salió sobre 6.039 puntos en vez de 7.605, porque se ejecutó en el Mac y a esa
base le faltaba i-DE entera — el 53% de la red española. El número no era erróneo, era
parcial, que es peor porque no lo parece.

## La torre manda

`torre:~/grid-core` con PostGIS en el puerto 5434. Es la que vive 24/7, la que corre el
cron mensual y la que tiene **todos** los datos:

- la red completa, i-DE incluida
- el catálogo de capas
- las geometrías descargadas

**Cualquier consulta cuyo resultado se vaya a enseñar se hace aquí.**

## El Mac es el taller

`~/grid-core` con su propio PostGIS, también en el 5434. Sirve para desarrollar y correr
los tests, y su base puede estar incompleta sin que pase nada... siempre que no se
confunda con la buena.

⚠️ **Antes de sacar cualquier cifra, comprobar en cuál de las dos se está.** El síntoma
es silencioso: la consulta funciona, tarda lo normal y devuelve un número plausible.

```bash
# ¿Cuántas subestaciones tiene esta base?
docker exec -i grid-core-postgis psql -U gridcore -d gridcore -c \
  "SELECT count(*) FROM red.subestacion"
```

Si no salen ~7.600, falta dato.

## Cómo se sincroniza

El código y el catálogo van del Mac a la torre:

```bash
cd ~/grid-core
rsync -az --exclude='__pycache__' --exclude='.pytest_cache' src/ torre:~/grid-core/src/
rsync -az --exclude='__pycache__' --exclude='.pytest_cache' tests/ torre:~/grid-core/tests/
rsync -az docs/ config/ pyproject.toml torre:~/grid-core/
```

Los **datos no se copian**: se vuelven a generar donde hagan falta. El volcado de
`capas.geometria` pesa 442 MB, y redescargar Red Natura son 43 peticiones y un minuto.
Copiar cientos de megas por la red para ahorrar un minuto de descarga no compensa.

## Copias de seguridad

- Mac: `~/grid-core/copias/`
- Torre: `~/grid-core-copias/`

Se hacen **antes** de tocar una clave primaria o de reescribir histórico, no después.
