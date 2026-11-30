#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/zhijuan}"
TARGET_REF="${1:-main}"
COMPOSE_FILE="${APP_DIR}/deploy/docker-compose.prod.yaml"
ENV_FILE="${APP_DIR}/.env"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8000/v1/health}"

if [ ! -f "${ENV_FILE}" ]; then
  echo "[deploy] Missing ${ENV_FILE}. Copy deploy/.env.prod.example first." >&2
  exit 1
fi

cd "${APP_DIR}"
PREV_SHA="$(git rev-parse --short HEAD 2>/dev/null || echo 'none')"
echo "[deploy] Current commit: ${PREV_SHA}, target: ${TARGET_REF}"

echo "[deploy] 1/6 Backing up PostgreSQL (if running)..."
bash "${APP_DIR}/deploy/backup-db.sh"

echo "[deploy] 2/6 Fetching and checking out ${TARGET_REF}..."
git fetch --tags origin
if git show-ref --verify --quiet "refs/remotes/origin/${TARGET_REF}"; then
  git checkout "${TARGET_REF}"
  git pull --ff-only origin "${TARGET_REF}"
else
  git checkout "${TARGET_REF}"
fi
NEW_SHA="$(git rev-parse --short HEAD)"
echo "[deploy] Checked out commit: ${NEW_SHA}"

echo "[deploy] 3/6 Ensuring PostgreSQL & RabbitMQ containers are healthy..."
mkdir -p "${APP_DIR}/data/postgres" "${APP_DIR}/data/rabbitmq" "${APP_DIR}/logs"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" up -d
for _ in $(seq 1 30); do
  if docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T postgres pg_isready -q 2>/dev/null; then
    break
  fi
  sleep 2
done
bash "${APP_DIR}/deploy/migrate-db.sh"

echo "[deploy] 4/6 Syncing Python venv & building Web frontend..."
if [ ! -x "${APP_DIR}/.venv/bin/python" ]; then
  python3 -m venv "${APP_DIR}/.venv"
fi
"${APP_DIR}/.venv/bin/pip" install -q --upgrade pip
"${APP_DIR}/.venv/bin/pip" install -q -r "${APP_DIR}/requirements-runtime.lock"

if [ -d "${APP_DIR}/apps/web" ]; then
  (cd "${APP_DIR}/apps/web" && npm ci --no-audit --no-fund && npm run build)
fi

echo "[deploy] 5/6 Syncing systemd units & restarting services..."
for unit in zhijuan-api.service zhijuan-worker.service zhijuan-scheduler.service; do
  sudo install -m 0644 "${APP_DIR}/deploy/systemd/${unit}" "/etc/systemd/system/${unit}"
done
sudo systemctl daemon-reload
sudo systemctl enable zhijuan-api zhijuan-worker zhijuan-scheduler
sudo systemctl restart zhijuan-api zhijuan-worker zhijuan-scheduler

echo "[deploy] 6/6 Running health check (${HEALTH_URL})..."
for i in $(seq 1 15); do
  if curl -fsS -m 3 "${HEALTH_URL}" >/dev/null 2>&1; then
    echo "[deploy] SUCCESS (${PREV_SHA} -> ${NEW_SHA})"
    systemctl is-active zhijuan-api zhijuan-worker zhijuan-scheduler
    exit 0
  fi
  sleep 2
done

echo "[deploy] FAILED health check! Inspect logs with: journalctl -u zhijuan-api -n 80" >&2
echo "[deploy] To rollback: git checkout ${PREV_SHA} && sudo systemctl restart zhijuan-api zhijuan-worker zhijuan-scheduler" >&2
exit 1
