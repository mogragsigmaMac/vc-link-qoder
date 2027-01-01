#!/usr/bin/env bash
# Run the Playwright smoke tests against the real stack: PostgreSQL, uvicorn, and Nginx serving
# the built frontend. Uses its own database, data directory, and ports, so nothing else is touched.
# Arguments go to Playwright, for example: ./scripts/e2e.sh admin.spec.ts
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export VCL_RUN_DIR="${ROOT}/.run/e2e"
export VCL_ENV_FILE="${VCL_RUN_DIR}/e2e.env"
export VCL_DB_NAME=vcl_e2e

if [[ ! -f "${ROOT}/frontend/dist/index.html" ]]; then
  echo "Error: the frontend is not built. Example: cd frontend && npm run build" >&2
  exit 1
fi
if ! PATH="$PATH:/usr/sbin" command -v nginx >/dev/null 2>&1; then
  echo "Error: Nginx is not installed. Example: sudo apt-get install -y nginx" >&2
  exit 1
fi

if [[ -d "$VCL_RUN_DIR" ]]; then
  "${ROOT}/deploy/stop.sh" >/dev/null
  rm -rf "$VCL_RUN_DIR"
fi
mkdir -p "$VCL_RUN_DIR"
cat >"$VCL_ENV_FILE" <<ENV
DATABASE_URL=postgresql+psycopg://vcl:vcl@127.0.0.1:5432/${VCL_DB_NAME}
VCL_DATA_DIR=${VCL_RUN_DIR}/data
VCL_API_HOST=127.0.0.1
VCL_API_PORT=${VCL_E2E_API_PORT:-8100}
VCL_WEB_PORT=${VCL_E2E_WEB_PORT:-8180}
ENV
set -a
# shellcheck disable=SC1090
source "$VCL_ENV_FILE"
set +a

"${ROOT}/deploy/init-local-pg.sh" >/dev/null
sudo -u postgres dropdb --if-exists --force "$VCL_DB_NAME"
"${ROOT}/deploy/init-local-pg.sh" >/dev/null

cd "${ROOT}/backend"
.venv/bin/alembic upgrade head 2>"${VCL_RUN_DIR}/alembic.log" || {
  cat "${VCL_RUN_DIR}/alembic.log" >&2
  exit 1
}
VCL_E2E_ADMIN_KEY="$(.venv/bin/vcl-admin bootstrap --name "超管小安" |
  grep -oE 'vcl_[A-Za-z0-9]{8}_[A-Za-z0-9_-]+' | head -1)"
export VCL_E2E_ADMIN_KEY
export VCL_E2E_BASE_URL="http://127.0.0.1:${VCL_WEB_PORT}"
export VCL_PLAINTEXT_KEY_FILE_ORIGIN="$VCL_E2E_BASE_URL"

trap '"${ROOT}/deploy/stop.sh" >/dev/null' EXIT
"${ROOT}/deploy/start.sh"

cd "${ROOT}/frontend"
npx playwright test "$@"

if grep -nE "Traceback|Internal Server Error" "${VCL_RUN_DIR}/vc-link-api.log"; then
  echo "Error: the API logged an unhandled error during the tests" >&2
  exit 1
fi
echo "server log: no tracebacks"
