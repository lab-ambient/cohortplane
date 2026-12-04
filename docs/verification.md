# Verification

Tests exercise behavior rather than serving as clinical evidence.

- Python: evaluation arithmetic, real multi-round training and inference; project isolation and revocation; task signatures; cancellation and stale leases; expiry exhaustion and retry; changed datasets; local export and minimum-cohort policies; idempotency and app capability gates; invalid/duplicate completion; subject leakage and finite inputs; restart persistence and audit hash chain; body/origin checks; concurrent atomic claims; controller output excludes raw record fields; optional MCP tool exposure.
- Browser: sign-in failure/success, all eight routes, model/node/workspace creation, node disable/enable, offline submission recovery, sign-out, and 320/390/1440-pixel layout. Actual records used in the main console captures come from the documented public experiment. Test-created workspaces use disposable synthetic metadata.
- Multi-process: public UCI experiment through real HTTP and two node processes.
- Multi-container: Compose gateway plus independent A/B nodes, three training rounds, held-out evaluation and authenticated local inference.
- TypeScript: SDK strict type checking.
- Packaging: built wheel installed in an isolated environment; API, console and bundled font assets resolved.
- Recovery: CLI backup checked for SQLite integrity and persisted run records.
- MCP: real stdio negotiation, read-only tools and immediate credential revocation (`uv run python scripts/verify_mcp.py`).
- Contracts: `uv run python scripts/check_contracts.py` checks exported manifests, JSON schemas and OpenAPI against executable definitions.

```sh
uv sync --extra dev --extra agent
uv run --extra dev --extra agent pytest -q
uv run ruff check .
uv run ruff format --check src scripts tests examples
npm ci --prefix sdk/typescript
npm run --prefix sdk/typescript typecheck
```

For browser checks, install Playwright locally (`npm install --no-save playwright`, `npx playwright install chromium`) or set `PLAYWRIGHT_MODULE` to an installed module. Set `CHROMIUM_PATH` only when using a custom browser executable. Start an isolated instance using `scripts/demo.py`, then:

```sh
COHORTPLANE_URL=http://127.0.0.1:8787 \
COHORTPLANE_TOKEN_FILE=.state/demo/owner.token \
node tests/browser.mjs
```

Screenshots are written to `docs/screenshots/`. The test creates an isolated acceptance workspace; it does not mutate the original research runs. Do not point acceptance tests at a sensitive production instance.

The FastAPI/Starlette version in the lockfile currently emits a TestClient httpx deprecation warning; the acceptance suite passes. It is not suppressed. These tests are not a comprehensive penetration test, performance benchmark or accessibility audit.
