#!/usr/bin/env bash
# Idempotent local PostgreSQL role and database for VC Link.
set -euo pipefail

DB_NAME="${VCL_DB_NAME:-vcl}"
DB_USER="${VCL_DB_USER:-vcl}"
DB_PASSWORD="${VCL_DB_PASSWORD:-vcl}"
DB_HOST="${VCL_DB_HOST:-127.0.0.1}"
DB_PORT="${VCL_DB_PORT:-5432}"

if ! command -v psql >/dev/null 2>&1; then
  echo "Error: psql is not installed." >&2
  echo "Install PostgreSQL, then rerun: ./deploy/init-local-pg.sh" >&2
  exit 1
fi

# Debian/apt clusters have a postgres OS user; Homebrew clusters use the installing user as superuser.
if id postgres >/dev/null 2>&1; then
  pg_admin() { sudo -u postgres "$@"; }
else
  pg_admin() { "$@"; }
fi

detect_pg_cluster() {
  if ! command -v pg_lsclusters >/dev/null 2>&1; then
    return 1
  fi
  pg_lsclusters --no-header 2>/dev/null | awk '
    $4 == "online" { print $1, $2; found = 1; exit }
    NR == 1 { first_ver = $1; first_name = $2 }
    END {
      if (!found && first_ver != "") {
        print first_ver, first_name
      }
    }
  '
}

start_postgres() {
  if pg_isready -h "$DB_HOST" -p "$DB_PORT" >/dev/null 2>&1; then
    return 0
  fi
  if command -v pg_ctlcluster >/dev/null 2>&1; then
    cluster="$(detect_pg_cluster || true)"
    if [[ -n "${cluster}" ]]; then
      # cluster is "<version> <name>", e.g. "16 main" or "17 main"
      # shellcheck disable=SC2086
      sudo pg_ctlcluster ${cluster} start >/dev/null 2>&1 || true
    fi
  fi
  if command -v service >/dev/null 2>&1; then
    sudo service postgresql start >/dev/null 2>&1 || true
  fi
  if [[ "$(uname -s)" == "Darwin" ]] && command -v pg_ctl >/dev/null 2>&1; then
    local datadir
    for datadir in "$(brew --prefix 2>/dev/null || echo /opt/homebrew)"/var/postgresql@*; do
      if [[ -f "${datadir}/PG_VERSION" ]]; then
        # Without a valid locale the macOS postmaster aborts: "became multithreaded during startup".
        LC_ALL=en_US.UTF-8 pg_ctl -D "$datadir" -l "${datadir}/server.log" start >/dev/null 2>&1 || true
        break
      fi
    done
  fi
  local i
  for i in $(seq 1 30); do
    if pg_isready -h "$DB_HOST" -p "$DB_PORT" >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.5
  done
  echo "Error: PostgreSQL is not accepting connections on ${DB_HOST}:${DB_PORT}." >&2
  echo "Start PostgreSQL, then rerun: ./deploy/init-local-pg.sh" >&2
  exit 1
}

start_postgres

pg_admin psql -d postgres -v ON_ERROR_STOP=1 <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '${DB_USER}') THEN
    CREATE ROLE ${DB_USER} LOGIN PASSWORD '${DB_PASSWORD}';
  ELSE
    ALTER ROLE ${DB_USER} WITH LOGIN PASSWORD '${DB_PASSWORD}';
  END IF;
END
\$\$;
SQL

if ! pg_admin psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'" | grep -q 1; then
  pg_admin createdb -O "${DB_USER}" "${DB_NAME}"
fi

pg_admin psql -v ON_ERROR_STOP=1 -d "${DB_NAME}" <<SQL
GRANT ALL ON SCHEMA public TO ${DB_USER};
ALTER SCHEMA public OWNER TO ${DB_USER};
SQL

echo "database: ${DB_NAME}"
echo "user: ${DB_USER}"
echo "url: postgresql+psycopg://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}"
echo "status: ready"
