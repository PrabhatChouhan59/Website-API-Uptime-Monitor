#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env.production ]]; then
  echo "Missing .env.production. Copy .env.example and add production values first." >&2
  exit 1
fi

COMPOSE=(docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml)
ACTIVE_SLOT="blue"
if [[ -f active-slot ]]; then
  ACTIVE_SLOT="$(cat active-slot)"
fi

if [[ "$ACTIVE_SLOT" == "blue" ]]; then
  TARGET_SLOT="green"
elif [[ "$ACTIVE_SLOT" == "green" ]]; then
  TARGET_SLOT="blue"
else
  echo "active-slot must contain either 'blue' or 'green'." >&2
  exit 1
fi

TARGET_SERVICE="api-${TARGET_SLOT}"
ACTIVE_SERVICE="api-${ACTIVE_SLOT}"

echo "Current API slot: $ACTIVE_SLOT"
echo "Preparing new API slot: $TARGET_SLOT"

# Pull the new image and apply database changes before switching traffic.
"${COMPOSE[@]}" pull "$TARGET_SERVICE" worker migrate
"${COMPOSE[@]}" run --rm migrate
"${COMPOSE[@]}" up -d --no-deps --force-recreate "$TARGET_SERVICE"

container_id="$("${COMPOSE[@]}" ps -q "$TARGET_SERVICE")"
if [[ -z "$container_id" ]]; then
  echo "Could not find the new API container." >&2
  exit 1
fi

healthy="false"
for attempt in $(seq 1 60); do
  health_status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}missing{{end}}' "$container_id")"
  if [[ "$health_status" == "healthy" ]]; then
    healthy="true"
    break
  fi
  if [[ "$health_status" == "unhealthy" ]]; then
    break
  fi
  sleep 2
done

if [[ "$healthy" != "true" ]]; then
  echo "New API slot did not become healthy. Existing traffic remains on $ACTIVE_SLOT." >&2
  docker logs --tail 80 "$container_id" || true
  exit 1
fi

# Nginx reloads gracefully. Existing requests can finish on the old workers.
cat > nginx/active-upstream.conf <<UPSTREAM
upstream uptime_backend {
    server ${TARGET_SERVICE}:8000;
    keepalive 16;
}
UPSTREAM

docker exec uptime-monitor-nginx nginx -t
docker exec uptime-monitor-nginx nginx -s reload
printf '%s\n' "$TARGET_SLOT" > active-slot

echo "Traffic now goes to $TARGET_SLOT. Allowing old requests to finish..."
sleep 10

"${COMPOSE[@]}" stop "$ACTIVE_SERVICE" || true
"${COMPOSE[@]}" up -d --no-deps worker

echo "Deployment finished. Active API slot: $TARGET_SLOT"
