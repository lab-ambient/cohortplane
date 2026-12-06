# Cohortplane

**Keep model use tied to current evidence.**

[Product website](https://lab-ambient.github.io/cohortplane/) · [Platform](https://lab-ambient.github.io/cohortplane/platform.html) · [Competitive landscape](docs/research/competitive-landscape.md)

Cohortplane is a **research control plane for evaluation evidence and deployment gates**.
Evaluate models at independent data nodes, record where the results apply, and block
governed model use when evidence expires, is revoked or no longer matches reported data.
The shipped workflow evaluates trusted logistic and administrator-provisioned ONNX binary models on numeric tables; federated training remains logistic only.

The distinctive workflow connects evaluation results to serving decisions: **allow → invalidate → block → revalidate → allow**. Training, node scheduling and the console support that experiment. Cohortplane runs independently of Somafold; [architecture references](docs/research/everyapp.md) document its design influences.

## Cross-node freshness confirmations

Scopes can require bounded-age, one-use confirmations from all evaluated nodes. Six real-model runs rejected all 24 injected remote-change, missing-file, missing-response and expiry cases without waiting for heartbeat updates. Equivalent on-demand checks tied; all six changes after confirmation remained allowed inside the freshness window.

[Use the feature, inspect the controls and all outcomes](docs/cross-node-freshness.md).

## Core improvement with real data

New: **evaluate and serve administrator-provisioned ONNX binary classifiers** under the existing evidence controls. Six real trained forests on WDBC/Banknote matched direct ORT probabilities exactly. Missing/revoked evidence and changed/unconfigured artifacts were refused. ONNX training and arbitrary-model sandboxing are not supported.

[Implementation, fair controls, full results and reproduction](docs/onnx-models.md).

## Earlier workflow experiment

12/12 reported invalidation cases blocked governed predictions. All three unchanged controls remained available. Six revalidations restored serving. All three unreported data changes remained allowed until the node heartbeat reported the new version; each then blocked.

Synthetic engineering cases; no user-adoption or general superiority claim. [Protocol, all outcomes and reproduction](docs/positioning-experiment.md).

## Who this is for

Research engineers exploring how model evaluations, dataset versions and applicability rules should govern deployment across independent data owners.

Use it to study and extend evidence-to-serving rules in a runnable reference workflow. If your primary need is general federated model training, choose an established execution framework; integrations with those engines are not shipped.

**Current scope:** Research software. The shipped runtime supports trusted logistic models and opt-in, administrator-provisioned ONNX binary classifiers on numeric tables. It is not an arbitrary-model runner. Data staying at a node does not establish privacy: secure aggregation and differential privacy are not implemented.

[Positioning and reusable public copy](docs/positioning.md)

## Run the complete local network

```sh
docker compose up --build -d
```

Open [the console](http://127.0.0.1:8788). Retrieve the owner credential locally with `docker compose exec control cat /state/owner.token`, and paste it into the sign-in form. Two independent nodes announce synthetic datasets and a baseline model is registered automatically. Launch an evaluation or a multi-round training run from **Runs**. Select the trained model for a subsequent evaluation or deployment.

The console is English and includes Overview, Evidence, Validation, Runs, Nodes, Models, Deployments, Applications, Access and Audit. Node containers mount only their own data volume; neither node receives the controller database, the other node's dataset, or the Docker socket.

## Develop and reproduce the public-data run

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --extra dev
uv run python scripts/demo.py --public-data
```

This starts the gateway at `http://127.0.0.1:8787`, two separate node processes and local inference at `http://127.0.0.1:8790`. It completes baseline evaluation, six training rounds, held-out evaluation and model deployment. The command prints the credential and report **file paths**, never the credentials. Omit `--public-data` for deterministic synthetic fixtures. Use a fresh `--directory` to preserve previous state.

The public experiment uses UCI WDBC: 569 records partitioned into two simulated sites, 406 training and 163 held-out records, with two fixed-transform features. It is an infrastructure reproducibility example, not external-site or clinical validation. [Method and results](docs/research/public-data.md).

## What works

- Project isolation; reader, operator, administrator and node credentials; credential revocation enforced on subsequent authentication checks.
- Independently deployed, outbound-polling nodes with private dataset configuration and local policy.
- Immutable model specifications and pinned dataset hashes.
- Signed, node-bound leases; atomic claims; bounded retries; idempotent submissions and completion; cancellation.
- Binary classification evaluation with per-node confusion counts, pooled accuracy, Brier score and log loss.
- Multi-round, record-weighted FedAvg for bounded logistic regression, producing registered model versions.
- Authenticated local inference with deployment revocation checked on every request.
- Capability modules for evaluation, training and serving; Python/TypeScript SDKs, CLI and optional MCP bridge.
- Durable SQLite state, hash-chained audit events, backup command and reproducible deployment.

## Evidence-driven model use

Version measurement and cohort definitions, bind model applicability to explicit criteria, plan validation within a budget, and enforce current evidence on every governed prediction. When enabled, project-wide enforcement prevents unmanaged deployments from bypassing the gate. Checks use recorded control-plane state; node data changes become visible after reporting, and in-flight requests are not retroactively cancelled.

```sh
uv run python scripts/evidence_demo.py --directory .state/evidence-demo --port 8800 --inference-port 8801
```

The public-data demonstration verifies **allow → invalidate → block → revalidate → allow**, including per-site checks and a deliberately failing scope. [Protocol, API, trust boundaries and reproduction](docs/evidence.md).

## Cross-domain experiments and acceleration

Health, document authentication and product quality use the same scheduling, evidence and serving protocol. Generic datasets use `record_id`; legacy `subject_id` remains supported. Current execution supports bounded logistic models and locally provisioned ONNX binary classifiers, not arbitrary uploaded models.

```sh
uv sync --extra dev --extra agent --extra accelerated
uv run python benchmarks/general.py
```

Set `compute_backend: "numpy"` on a local dataset to enable the optional accelerated trainer. Scalar remains the dependency-light default. Both paths enforce the same schema, hashes, local permissions and work limits. Pin a backend per node journal; switching numerical implementations during retries can change the exact result digest.

[Cross-domain results and performance](docs/research/general-infrastructure.md) · [Interactive experiments](https://lab-ambient.github.io/cohortplane/experiments.html)

## Fair comparison and attribution

The public records belong to UCI dataset creators. Lab Ambient authored the experiments and measured the results. A [36-case paired comparison](docs/research/fair-comparison.md) runs our FedAvg against official Flower FedAvg/FedAdam and centralized training; matched FedAvg results agree. In 39 synthetic policy cases, Cohortplane, an explicit reference and MLflow with a custom metadata adapter return equivalent decisions. These comparisons do not establish a competing-runtime speed or overall product advantage.

## Architecture and measured evidence

[Architecture, language decisions and experiments](docs/research/architecture-and-performance.md) records 20 matched Flower aggregation cases, Python/NumPy/Go kernel timings and five real controller-restart trials. Raw results and reproduction scripts are included. These are bounded experiments, not a claim of overall superiority.

## Scope and trust

This release executes **trusted logistic kernels and opt-in pinned ONNX binary classifiers** over numeric feature tables. It does not accept uploaded Python, pickle, arbitrary containers or remote shell commands. It is a working research platform foundation, not an arbitrary-model execution sandbox or a finished hospital production system.

Raw dataset records are not uploaded by the node protocol. Aggregate results and trained weights can still reveal information. This implementation provides neither differential privacy nor secure aggregation, and it has no clinical or regulatory certification. Node operators remain trusted; the controller cannot prove that their reported results are truthful. [Threat model](docs/security.md) · [Implemented scope and production gates](docs/status.md).

## Documentation

[Architecture](docs/architecture.md) · [EveryApp study](docs/research/everyapp.md) · [API and SDK](docs/api.md) · [Node configuration](docs/nodes.md) · [Operations](docs/operations.md) · [Verification](docs/verification.md)

## Verify

```sh
uv run pytest -q
uv run ruff check .
uv run ruff format --check src scripts examples tests
npm ci --prefix sdk/typescript
npm run --prefix sdk/typescript typecheck
```

Browser acceptance is in `tests/browser.mjs`; set `COHORTPLANE_URL` and `COHORTPLANE_TOKEN_FILE` for a disposable acceptance instance. It creates an isolated test workspace. See the verification guide for the complete command.

Licensed under the [Apache License 2.0](LICENSE). Locally bundled Manrope retains its SIL Open Font License. Public research data keeps its own attribution and license. No private Somafold code is included.

### Architectural strengths and boundaries

Scoped predictions resolve current recorded evidence, definitions and site state through one control-plane workflow. Read the [code-level comparison](docs/research/architectural-position.md) and [lookup optimization with costs](docs/research/optimization-plan.md). This is implemented integration, not a demonstrated overall advantage over Flower, FLARE, MLflow or OPA.

## Integration improvements

[Check local dataset freshness before governed inference](docs/local-freshness.md). Includes reproducible checks, current limitations and an external comparison protocol that has not yet been run.
