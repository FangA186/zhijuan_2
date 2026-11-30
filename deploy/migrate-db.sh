#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/zhijuan}"
COMPOSE_FILE="${APP_DIR}/deploy/docker-compose.prod.yaml"
ENV_FILE="${APP_DIR}/.env"
SQL_DIR="${APP_DIR}/database"

if [ ! -f "${ENV_FILE}" ]; then
  echo "[migrate] Missing ${ENV_FILE}" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

PG_DB="${POSTGRES_DB:-zhijuan}"
PG_USER="${POSTGRES_USER:-zhijuan_app}"

run_psql() {
  docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T postgres \
    psql -v ON_ERROR_STOP=1 -U "${PG_USER}" -d "${PG_DB}" "$@"
}

echo "[migrate] Ensuring schema_migrations ledger table exists..."
run_psql -q <<'SQL'
CREATE TABLE IF NOT EXISTS schema_migrations (
  filename TEXT PRIMARY KEY,
  applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
SQL

shopt -s nullglob
for sql_file in "${SQL_DIR}"/[0-9][0-9][0-9]_*.sql; do
  base="$(basename "${sql_file}")"
  already="$(run_psql -tAc "SELECT 1 FROM schema_migrations WHERE filename = '${base}'")"
  if [ "${already}" = "1" ]; then
    echo "[migrate] SKIP ${base} (already applied)"
    continue
  fi
  echo "[migrate] APPLY ${base}"
  { cat "${sql_file}"; printf '\nCOMMIT;\n'; } | run_psql
  run_psql -q -c "INSERT INTO schema_migrations (filename) VALUES ('${base}');"
done

echo "[migrate] All migrations up to date."
