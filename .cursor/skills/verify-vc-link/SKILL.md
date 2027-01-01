---
name: verify-vc-link
description: Verify VC Link Web sign-in, inbox, CLI and remote MCP behavior on a private native stack. Use for onboarding, remembered login and original Key recovery acceptance, regression evidence or pre-release checks.
---

# Verify VC Link

Start at the repository root. Read the [feature map](features/README.md) and the matching journey.
Use the [V1 acceptance criteria](../../../docs/agent-onboarding-v2.md). Do not drive the public server.

## Launch

Use a non-root macOS or Linux account. Put Node 22, npm, uv, PostgreSQL 16 tools
(`initdb`, `postgres`, `pg_isready`), Nginx and `lsof` on PATH.
Use the installed Nginx MIME table. On a clean checkout install dependencies once:

```sh
(cd backend && uv sync --frozen --all-groups)
(cd frontend && npm ci && npx playwright install chromium)
```

Use the pinned Playwright browser by default. If it is absent and this Mac has the local
Chromium 1247 headless shell, select that executable for this shell only and disclose the override:

```sh
export VCL_VERIFY_CHROMIUM="$HOME/Library/Caches/ms-playwright/chromium_headless_shell-1247/chrome-headless-shell-mac-arm64/chrome-headless-shell"
test -x "$VCL_VERIFY_CHROMIUM"
```

Run the complete existing journey:

```sh
.cursor/skills/verify-vc-link/verify baseline
```

Each command owns one temporary stack and tears it down before exit. The runner builds the checked-out
Vue UI in scratch, initializes a socket-only private cluster, runs Alembic, bootstraps a temporary admin,
and starts one uvicorn worker behind the repository Nginx template on two dynamic loopback ports.
It seeds employees and a task through the API. Wait for `doctor PASS` and the task code before interpreting results.
No user-supplied URL, database, key, browser profile or server is needed. Never use the shared e2e drop script here.
Independent runs have separate ports, directories, cookies and records. Do not reinstall dependencies during a run.

## Doctor

```sh
.cursor/skills/verify-vc-link/verify doctor
```

This command provisions a fresh instance, checks it, then closes it. Every drive runs the same read-only check
on its own instance before the first test. It verifies listener ownership, health, the built HTML,
database directory and active credential hashes in a read-only transaction. It does not attach to running services.
If the browser is missing, doctor alone may pass. Check the browser executable and rerun the failed journey.

## Drive

Run these independently. A nonzero exit is a failure, including an unimplemented path.

```sh
.cursor/skills/verify-vc-link/verify baseline
.cursor/skills/verify-vc-link/verify v1
.cursor/skills/verify-vc-link/verify account
```

- `baseline` checks real login, page reload, logout, two inboxes, CLI and network MCP, plus CLI refusals.
- `v1` checks sidebar and direct routes, three client guides, keyboard navigation, narrow viewports and downloads.
  It checks every listed archive through Nginx and clicks the four Skill links. An absent CLI platform is not certified.
- `account` checks the 7-day opt-in, personal and admin access, and the original-key endpoint.
  It checks a confirmed personal .key download using a temporary employee, then deletes the file. Never retain it as evidence.
  Keep missing routes red even if a fallback middleware returns the expected denial code.

Use the login form labelled `API Key` and the `登录` button. Use the navigation named `主导航`.
Do not set UI state through JavaScript. The only simulated device is the clipboard in the copy tests:
it compares the write in memory, never touches the operator's clipboard and does not prove OS paste.

## Additional gates

To check a standalone CLI use `VCL_VERIFY_CLI=/absolute/path/to/vcl` for the baseline command only.
Use a trusted, already verified executable. The runner gives it only synthetic credentials and records its path.
For the repository checks with installed dependencies, run:

```sh
make VCL_ISOLATED=1 verify
make VCL_ISOLATED=1 e2e
```

The first runs the backend and frontend check targets against a private database. It does not run doctor or seed a browser.
The second boots a hash-only admin, then enables personal files on the isolated Web origin only.
It verifies downloads after reload with disposable credentials. For the other journeys
the launcher gives the API and bootstrap a disposable encryption key and allows only its own loopback origin.
Run `account` separately for the encrypted path. Keep deployment secrets out of checkout .env files.

## Evidence

Each run prints its unique `.run/verify-vc-link/<mode>-<id>/` directory. Keep the following together:

- `doctor.json` identifies the git revision, HTML digest, health, port owners and synthetic users.
- `browser.json` records actions, routes, browser build and failures. Pair each action with its PNG and ARIA text.
  Never capture displayed secrets. No raw HTTP traces, session cookies, plaintext keys or secret dialogs.
- Read CLI stdout, stderr and exit code in the numbered JSON transcripts. Compare them with `mcp-*.json`
  and the actual inbox rows. Check `readback.json` after the journey, `session.json` for server lifetimes
  and `access.json` for key policy results.
- `downloads.json` lists the actual files and their digests, alongside the three credential-free Markdown guides.
- `result.json` records pass or failure and cleanup. A missing file or failed cleanup invalidates the run.
  Report the first unmet condition and unexecuted downstream steps. Never report an absent button as a passing skip.

## Cleanup

The runner stops its own child processes in reverse order and removes only its scratch tree, including the database
and temporary browser profile. On failure, check `scratch_removed` and `listeners_closed` when ports were allocated.
Confirm the evidence still opens. Do not kill by process name, delete evidence or drop an existing database.
After a hard interruption inspect the exact PIDs and paths first. Never stop an unidentified listener.

## Helpers

[verify](verify) owns launch, checks, evidence and teardown. It re-executes the repo's Python environment.
It invokes [browser.cjs](browser.cjs) as `node .cursor/skills/verify-vc-link/browser.cjs` by absolute path
with `frontend/` as the working directory and a private JSON message on stdin. Run it only via the commands above.
Both helpers must be executable. If the routes or labels change, update the feature file and its matching assertion.
