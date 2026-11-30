#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/zhijuan}"
COMPOSE_FILE="${APP_DIR}/deploy/docker-compose.prod.yaml"
ENV_FILE="${APP_DIR}/.env"
BACKUP_DIR="${BACKUP_DIR:-${APP_DIR}/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"

if [ ! -f "${ENV_FILE}" ]; then
  echo "[backup] Missing ${ENV_FILE}; skipping backup." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

PG_DB="${POSTGRES_DB:-zhijuan}"
PG_USER="${POSTGRES_USER:-zhijuan_app}"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

if ! docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" ps --status running postgres | grep -q postgres; then
  echo "[backup] PostgreSQL container is not running; nothing to dump."
  exit 0
fi

STAMP="$(date -u +%Y%m%d-%H%M%S)"
OUT_FILE="${BACKUP_DIR}/${PG_DB}-${STAMP}.sql.gz"

echo "[backup] Dumping ${PG_DB} -> ${OUT_FILE}"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T postgres \
  pg_dump -U "${PG_USER}" -d "${PG_DB}" --no-owner --no-privileges \
  | gzip -9 > "${OUT_FILE}"

chmod 600 "${OUT_FILE}"
find "${BACKUP_DIR}" -type f -name "${PG_DB}-*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete
echo "[backup] Done ($(du -h "${OUT_FILE}" | awk '{print $1}'))"
