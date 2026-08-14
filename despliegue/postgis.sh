#!/usr/bin/env bash
# Levanta PostGIS para grid-core sin depender del plugin compose de Docker,
# que no está instalado en la torre. Equivale al servicio del docker-compose.yml.
set -euo pipefail

NOMBRE=grid-core-postgis
PUERTO=${GRID_PUERTO:-5434}

if docker ps -a --format '{{.Names}}' | grep -qx "$NOMBRE"; then
    docker start "$NOMBRE" >/dev/null
    echo "$NOMBRE ya existía: arrancado"
else
    docker run -d --name "$NOMBRE" --restart unless-stopped \
        -e POSTGRES_USER=gridcore -e POSTGRES_PASSWORD=gridcore -e POSTGRES_DB=gridcore \
        -p "${PUERTO}:5432" \
        -v grid-pgdata:/var/lib/postgresql/data \
        --health-cmd 'pg_isready -U gridcore' --health-interval 5s --health-retries 10 \
        postgis/postgis:16-3.4 >/dev/null
    echo "$NOMBRE creado en el puerto $PUERTO"
fi

echo -n "esperando a que responda"
for _ in $(seq 1 40); do
    if docker exec "$NOMBRE" pg_isready -U gridcore >/dev/null 2>&1; then
        echo " · listo"
        docker exec "$NOMBRE" psql -U gridcore -d gridcore -c "CREATE EXTENSION IF NOT EXISTS postgis" >/dev/null
        docker exec "$NOMBRE" psql -tA -U gridcore -d gridcore -c "SELECT 'PostGIS ' || PostGIS_Version()"
        exit 0
    fi
    echo -n "."
    sleep 3
done
echo " · NO respondió a tiempo"
exit 1
