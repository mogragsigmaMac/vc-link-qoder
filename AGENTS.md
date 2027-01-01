# VC Link agent notes

VC Link is an internal multi-project workbench. One Python core serves three entries: FastAPI `/api/v1`, FastMCP `/mcp`, and the `vcl` HTTP CLI. `vcl-admin` is the only local process that talks to PostgreSQL.

## Scope

- Current delivery extends the Phase 3 MVP with V1 Agent onboarding, optional 7-day Web sessions, and individual Key recovery.

## Hard constraints

- No Docker. No `Dockerfile`, no Compose. Deploy with native PostgreSQL, uvicorn, systemd, and Nginx.
- Run the API with `uvicorn --workers 1` so FastMCP session state stays in one process.
- `backend/vcl/domain` and `backend/vcl/services` must not import FastAPI, FastMCP, or Typer.
- `vcl` is an HTTP client. It must not open the database. Credentials come from `VCL_API_KEY` or `~/.config/vcl/credentials` mode 600.
- Keep `frontend/src/api/schema.d.ts` generated from the backend OpenAPI document. `make verify` fails on drift.
- Every frontend call goes through `frontend/src/api/` with generated types. Colors, type sizes, and spacing come from `frontend/src/theme/tokens.ts`. Build pages from `frontend/src/components/`.
- API keys are `vcl_<8-char-prefix>_<32-byte-base64url-secret>`. Authenticate by prefix + SHA-256. Normal recovery uses an authenticated encrypted copy bound to the Key and owner, with decryption keys separate from the database and source. Only the owner or an admin may reveal one active encrypted Key at a time via a trusted, same-origin, audited Web session.
- Explicit internal-deployment exception: setting `VCL_PLAINTEXT_KEY_FILE_ORIGIN` to one exact origin (including port) opts into plaintext personal Key files in PostgreSQL for this deployment. This exposes Keys in database copies/backups and, on HTTP, in transit. Store on issuance or after successful Web login with that exact Key, never derive values from hashes, downgrade encrypted copies or persist them in Web storage. This origin does not enable trusted features.
- Only the owner may explicitly download one active personal `.key` file from My Keys via an audited, same-origin Web session. Enforce ownership on the server even for admins. No bulk, CLI, or MCP retrieval. Never embed credentials in guides, prompts, Skill archives, logs or URLs. Only the local runtime may load the specified file; keep its contents out of Agent context.

## Verify

The single inner-loop command is:

```bash
make verify
```

It runs backend ruff/mypy/pytest against real PostgreSQL, regenerates and diffs `schema.d.ts`, then frontend lint, `vue-tsc --noEmit`, vitest, and `npm run build`.

`make e2e` runs the Playwright smoke tests in `frontend/e2e/` against PostgreSQL, uvicorn, and Nginx with their own database and ports. Run it after any change to a page or an API response.

Local native loop: `./deploy/init-local-pg.sh`, `cd backend && uv run alembic upgrade head`, `uv run vcl-admin bootstrap --name "Admin"`, then `./deploy/start.sh`. It also serves `frontend/dist` on port 8080 when Nginx is installed. Stop with `./deploy/stop.sh`.
CI runs `make verify` and `make e2e` with native PostgreSQL and Nginx.
