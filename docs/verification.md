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

## Aggregate visualization checks

The coordinating agent reports `node tests/visuals.mjs`, `node tests/visuals-browser.mjs` and all 15 Python tests passing after this extension. The documenter inspected test sources and capture inventory without rerunning the suites. Local and Compose gateways were also reported to serve the latest `visuals.js` bytes, with the Compose control service healthy.

The Node check covers weighted round arithmetic, partial-round exclusion, pinned dataset-version cohort separation, empty states and escaped labels. A regression checks that a partially completed next round does not move the default contribution context away from the completed trajectory round.

The visualization browser check is read-only and requires the populated public-data demo, including its six-round training run. Follow [public-data reproduction](research/public-data.md), using a separate directory and unused ports:

```sh
uv run python scripts/demo.py --public-data --directory .state/reproduction --port 8789 --inference-port 8792
```

With that process running, use the same `PLAYWRIGHT_MODULE` and optional `CHROMIUM_PATH` setup as `tests/browser.mjs`:

```sh
node tests/visuals.mjs
COHORTPLANE_URL=http://127.0.0.1:8789 COHORTPLANE_TOKEN_FILE=.state/reproduction/owner.token node tests/visuals-browser.mjs
```

The browser check covers displayed demo metrics and confusion counts, round selection, parameter changes retaining the selected round, model switching, seven visualization surfaces at 1440/390px without page overflow, a final 320px audit layout check and no JavaScript page errors. Captures are `.impeccable/review/visuals/{overview,evaluation,training,nodes,models,deployments,audit}-{1440,390}.png`; see [linked captures](console-design.md#visualization-evidence).

The finish reviewer’s initial partial-round context finding was corrected and regression-tested, then resolved with a scoped ship verdict. The detector attempt returned permission denied; no detector result is available. This verifies scoped console behavior, not clinical performance, comprehensive accessibility or production readiness.

## Workflow and inspection checks

The coordinating agent reports `node tests/journey.mjs`, `node tests/visuals.mjs`, `node tests/journey-browser.mjs`, all 15 Python tests, Ruff and diff checks passing. The full eight-route browser mutation regression also passed on an isolated synthetic demo at port 8794, subsequently stopped; its temporary screenshot changes were restored. The documenter inspected source and capture inventory without rerunning the suites.

The journey Node check covers ancestry ordering and cycle bounds, empty and reader states, escaped node names, policy recovery and pending/queued timeline states. The read-only journey browser check uses the populated six-round public-data demo described above. It exercises workflow transitions, guided training form prefill, expanded node metadata, ancestry navigation, linked model selection, round/job selection, issue filtering, completed-round chart synchronization and selected-round persistence after refresh. All six captured surfaces are checked for page overflow at 320/390/1440px, with no JavaScript page errors. Opening the guided form does not submit a run.

```sh
node tests/journey.mjs
node tests/visuals.mjs
COHORTPLANE_URL=http://127.0.0.1:8789 COHORTPLANE_TOKEN_FILE=.state/reproduction/owner.token node tests/journey-browser.mjs
```

Use the same Playwright setup and running public-data instance as the visualization checks. The twelve captures at `.impeccable/review/journey/{login,overview,nodes,lineage,execution,deployments}-{1440,390}.png` are local ignored review artifacts, not shipped assets. An independent finish review inspected them and the source and returned a scoped ship disposition with no findings. The detector launcher completed once through `sh` with output `[]`. Neither result establishes comprehensive accessibility, security, clinical performance or production readiness.

The coordinating agent also verified byte-identical `app.js`, `journey.js`, `icons.js` and `style.css` from local services on ports 8787 and 8788, with Docker control healthy. This verifies the local research runtime. The separate product website is now published on GitHub Pages; the authenticated runtime remains self-hosted.


## Independent product website

The static `website/` directory is published at https://lab-ambient.github.io/cohortplane/ through `.github/workflows/pages.yml`. It does not expose a controller, credentials or live datasets. Pages publication succeeded in [run 47284982952](https://github.com/lab-ambient/cohortplane/actions/runs/47284982952).

`tests/site-browser.mjs` passed against both the local static server and the public GitHub Pages URL: all four pages, 320/390/1440px widths, branded navigation, workflow stages, setup navigation, clipboard feedback and no browser/resource errors. Every published site file was compared byte-for-byte with the local build. An independent reviewer returned `ship` for the supplied code, brief and eight desktop/mobile captures, with no material fixes; no comp fidelity or seed verification was claimed.

To repeat with Playwright installed:

```sh
SITE_URL=https://lab-ambient.github.io/cohortplane/ node tests/site-browser.mjs
```

The console journey browser checks, visual/journey data checks and 15 Python tests also passed after the ownership update. The existing Starlette/httpx deprecation warning remains.

## Evidence lifecycle acceptance

`tests/test_evidence.py` covers dependency supersession, expiry, latest-evidence revocation, dataset changes, exact run binding, per-site failure despite a passing pooled score, budget exclusions, stale-plan rollback, idempotent launch, project enforcement, cross-project isolation, reader denial and strict contracts. The complete backend suite contains 22 tests at this revision.

Run `uv run python scripts/evidence_demo.py` in a fresh directory for the public-data allow/block/revalidate lifecycle. Then run `node tests/evidence-browser.mjs` (Playwright required); it defaults to that demo on port 8800. It creates actual definitions and plans, launches evaluations, navigates to source runs, checks required deployment scope and checks 320/390/1440 layouts. Set `COHORTPLANE_URL` and `COHORTPLANE_DEMO` for another disposable instance. CI includes this lifecycle and browser flow.

The recorded lifecycle proves policy invalidation and recovery, not greater predictive accuracy or clinical validity. The planner is deterministic and uses operator estimates.

## General runtime and performance acceptance

The suite now has 27 tests when the accelerated extra is installed. `tests/test_general_runtime.py` verifies both numerical backends retain data/context/policy guards, generic record IDs retain split isolation, reserved feature names remain prohibited, and readers do not block behind a writer or mutate their query-only snapshot. Without NumPy the three conformance parameterizations skip; CI explicitly installs the accelerated extra.

`benchmarks/general.py` exercises three public datasets, 36 domain cases and nine scale cases through 32 simulated nodes. CI checks correctness rather than unstable timing thresholds. `benchmarks/http_load.py` measures real HTTP separately; `benchmarks/regression.py` retains the matched aggregation and abrupt-restart checks. Full methods, before/after results and limitations are in [the experiment report](research/general-infrastructure.md). Website CI regenerates aggregate views from recorded reports and rejects drift, then checks all five pages and the domain selector.
