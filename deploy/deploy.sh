#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/zhijuan}"
MODE="${1:---skip-git}"
COMPOSE_FILE="${APP_DIR}/deploy/docker-compose.prod.yaml"
ENV_FILE="${APP_DIR}/.env"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8000/v1/health}"

if [ ! -f "${ENV_FILE}" ]; then
  echo "[deploy] Missing ${ENV_FILE}. Copy deploy/.env.prod.example to ${ENV_FILE} and fill secrets first." >&2
  exit 1
fi

cd "${APP_DIR}"
mkdir -p "${APP_DIR}/data/postgres" "${APP_DIR}/data/rabbitmq" "${APP_DIR}/data/runtime" \
         "${APP_DIR}/data/uploads" "${APP_DIR}/secrets" "${APP_DIR}/logs" "${APP_DIR}/backups"
chmod 700 "${APP_DIR}/secrets" "${APP_DIR}/backups"

echo "[deploy] 1/5 Backing up PostgreSQL (if running)..."
bash "${APP_DIR}/deploy/backup-db.sh"

if [ "${MODE}" != "--skip-git" ] && [ -d "${APP_DIR}/.git" ]; then
  echo "[deploy] 2/5 Pulling git ref ${MODE}..."
  git fetch --tags origin
  if git show-ref --verify --quiet "refs/remotes/origin/${MODE}"; then
    git checkout "${MODE}"
    git pull --ff-only origin "${MODE}"
  else
    git checkout "${MODE}"
  fi
else
  echo "[deploy] 2/5 Using workspace synced by CI/CD (--skip-git)."
fi

echo "[deploy] 3/5 Starting PostgreSQL & RabbitMQ and running migrations..."
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" up -d postgres rabbitmq
for _ in $(seq 1 30); do
  if docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T postgres pg_isready -q 2>/dev/null; then
    break
  fi
  sleep 2
done
bash "${APP_DIR}/deploy/migrate-db.sh"

echo "[deploy] 4/5 Building backend image (BuildKit cache) & starting full Docker stack..."
DOCKER_BUILDKIT=1 docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" build api
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" up -d --remove-orphans

echo "[deploy] 5/5 Verifying API health (${HEALTH_URL})..."
for _ in $(seq 1 25); do
  if curl -fsS -m 3 "${HEALTH_URL}" >/dev/null 2>&1; then
    echo "[deploy] SUCCESS! Container status:"
    docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" ps
    docker image prune -f >/dev/null 2>&1 || true
    exit 0
  fi
  sleep 2
done

echo "[deploy] FAILED health check! Recent API logs:" >&2
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" logs --tail=60 api >&2
exit 1
