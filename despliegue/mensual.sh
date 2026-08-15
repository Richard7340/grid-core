#!/usr/bin/env bash
# Ciclo mensual de grid-core. Lo llama el cron varios días del mes porque cada gestor
# de red publica cuando quiere: REE entre el 1 y el 5, las distribuidoras entre el 1 y
# el 9. Volver a ejecutarlo no hace daño: lo ya cargado se detecta y se salta.
set -uo pipefail

export PATH="$HOME/.local/bin:$PATH"
RAIZ="$HOME/grid-core"
BOLETINES="$RAIZ/boletines"
REGISTRO="$RAIZ/boletines/grid-core.log"

mkdir -p "$BOLETINES"
cd "$RAIZ" || exit 1

marca() { date '+%Y-%m-%d %H:%M:%S'; }

echo "[$(marca)] arranca el ciclo mensual" >> "$REGISTRO"

# El contenedor puede estar parado si la torre se reinició.
docker start grid-core-postgis >/dev/null 2>&1

salida=$(uv run grid mensual 2>&1)
codigo=$?

# Las tres distribuidoras que no publican dato accesible (i-DE, Viesgo y E-Redes) se
# traen del servicio abierto de la CNMC, que además sirve de contraste para las demás.
# Va un mes por detrás, así que se intenta siempre: cuando publique, entrará solo.
# La CNMC publica generación y demanda en servicios distintos: hay que pedir los dos.
for servicio in gen dem; do
    cnmc=$(uv run grid cnmc --servicio "$servicio" 2>&1)
    echo "[$(marca)] CNMC ($servicio):" >> "$REGISTRO"
    echo "$cnmc" | sed 's/^/    /' >> "$REGISTRO"
done

if [ $codigo -ne 0 ]; then
    echo "[$(marca)] ERROR (código $codigo)" >> "$REGISTRO"
    echo "$salida" >> "$REGISTRO"
    exit $codigo
fi

periodo=$(echo "$salida" | head -1 | grep -oE '[0-9]{4}-[0-9]{2}' | head -1)
periodo=${periodo:-$(date '+%Y-%m')}
fichero="$BOLETINES/boletin-$periodo.txt"

# Solo se reescribe si cambió, para no perder la marca de cuándo salió la novedad.
if [ ! -f "$fichero" ] || ! echo "$salida" | diff -q - "$fichero" >/dev/null 2>&1; then
    echo "$salida" > "$fichero"
    cambios=$(echo "$salida" | grep -cE '^\s{2}\S.*MW$' || true)
    echo "[$(marca)] boletín de $periodo actualizado · $cambios líneas de cambio" >> "$REGISTRO"
else
    echo "[$(marca)] sin novedades respecto al boletín anterior de $periodo" >> "$REGISTRO"
fi
