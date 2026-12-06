# Evidence-driven execution

Cohortplane binds model use to versioned definitions and actual evaluation results. This is an implemented research governance protocol, not clinical certification. It extends the existing node network, run scheduler, model registry, local serving and audit trail.

## The lifecycle

1. An administrator registers a measurement definition (ordered features, units, method, window, source and transform version) and a cohort definition (declared inclusion/exclusion criteria).
2. Node operators bind local datasets to those IDs. Heartbeats advertise these IDs and dataset hashes; raw records stay local.
3. An administrator defines an applicability scope: model, definitions, dataset, exact participating nodes, per-node minimum records, metric thresholds and validity period.
4. An operator creates a budgeted validation plan. The deterministic planner selects pending scopes by priority divided by estimated cost, excludes ineligible dependencies and already eligible scopes, and records selected/excluded reasons. Costs are operator-defined units, not actual cloud billing or learned information gain.
5. Launching a plan creates signed evaluation runs through the existing scheduler. Launch is atomic and idempotent. Successful scoped runs automatically produce evidence; there is no API to upload a fabricated passing evidence record.
6. Evidence checks each participating site's results and the pooled results. A passing pooled score cannot conceal a failing site. A completed run may still produce failed evidence.
7. A deployment bound to the scope is permitted only while its decision is eligible. The serving node re-resolves authorization and evidence for every prediction. The caller must declare matching measurement and cohort IDs. The node also verifies its current local CSV against the accepted evidence hash before prediction; see [local freshness](local-freshness.md).
8. Supersession, revocation, expiry, a changed advertised dataset hash, unavailable nodes or a newer failed evaluation blocks the scope. Re-register changed definitions, update node bindings, create a new scope and evaluate again to restore eligibility.

Definitions are immutable payloads with content digests and revision links. Revocation/supersession metadata can change. The latest evaluation wins; revoking or failing it does not fall back to an older passing result. The workspace exposes dependency edges linking definitions, models, scopes, runs, evidence, plans and deployments.

## Project enforcement

Existing projects default to `legacy_compatible`: unscoped deployments continue to work and are explicitly labeled unmanaged. An administrator can set `require_evidence: true` through the console or `PUT /api/projects/{project}/governance-policy`. This prevents new unscoped deployments and blocks resolution of existing unscoped deployments. Disabling optional application modules does not disable evidence enforcement.

A blocked upstream resolution currently surfaces as HTTP 503 at the local inference gateway. Missing or mismatched prediction context surfaces as 409. Both refuse prediction; clients should inspect the scope decision for the specific reason rather than repeatedly retrying blindly.

## API and tools

All paths below are prefixed with `/api/projects/{project}`. Project reader access includes workspace and decision reads; definitions, scopes, revocation and governance require administrator access; planning and execution require operator access.

| Method and path | Purpose |
| --- | --- |
| `GET /evidence-workspace` | Definitions, scopes, decisions, evidence, plans, graph and governance |
| `POST /measurements` | Register or supersede a measurement definition |
| `POST /cohorts` | Register or supersede a declared cohort definition |
| `POST /scopes` | Bind model applicability and validation criteria |
| `GET /scopes/{id}/decision` | Recompute current eligibility and reasons |
| `POST /validation-plans` | Create a budgeted draft |
| `POST /validation-plans/{id}/execute` | Launch selected evaluations idempotently |
| `POST /evidence-resources/{kind}/{id}/revoke` | Revoke a measurement, cohort, scope or evidence record |
| `PUT /governance-policy` | Require evidence for all deployment resolutions |

The checked-in [OpenAPI schema](openapi.json) and [JSON contracts](contracts/) are authoritative. `RunInput.scope_id` binds an evaluation; `DeploymentInput.scope_id` binds serving; `PredictionInput.measurement_id` and `cohort_id` declare caller context.

Python and TypeScript SDKs include definition registration, scope decisions, planning, execution, governance and revocation methods. The generic `cohortplane request` CLI accesses the same HTTP routes. Read-only MCP exposes `inspect_evidence` and `check_capability`; explicit write mode also exposes `plan_validation` and `execute_validation`. Gateway RBAC remains authoritative.

## Reproduce the public-data lifecycle

```sh
uv sync --extra dev --extra agent
uv run python scripts/evidence_demo.py --directory .state/evidence-demo --port 8800 --inference-port 8801
```

Use a fresh directory. Open `http://127.0.0.1:8800/#evidence` and use the credential file printed by the script. The script uses the existing UCI WDBC public-data experiment on two simulated sites, completes training, registers definitions and scopes, evaluates and enables project enforcement. It then supersedes a measurement, verifies blocking, updates node bindings and validates a replacement scope. A stricter scope demonstrates failed criteria. Validation contains a pending plan to inspect and launch.

Observed inference statuses are **200 → 503 → 200**. The version update deliberately retains the same numerical transform: this proves conservative invalidation and recovery, not device calibration or improved prediction accuracy. [Recorded aggregate lifecycle](research/results/evidence-lifecycle.json). Public-data preparation, license and split limitations remain those of the [original experiment](research/public-data.md).

## Architecture and trust boundaries

`evidence_contracts.py` owns strict transport definitions. `control/evidence.py` implements decisions, dependency validation, planning and evidence recording over the durable store. `control/evidence_api.py` adapts those operations to authenticated HTTP. Scheduler completion records evidence in the same transaction; signed node jobs carry the definition context. Node execution rejects a mismatch with local dataset bindings. Serving uses the existing deployment-resolution boundary. Console, SDKs, CLI and MCP use these APIs, without a separate source of policy truth.

This separation supports alternate storage and scheduling implementations, but the current implementation still uses one SQLite controller and trusted bounded logistic kernels and opt-in administrator-provisioned ONNX binary classifiers. It is not an independently deployed policy microservice, general model runtime or HA control plane.

Cohort criteria are operator declarations: there is no query engine that verifies patient membership. Feature values and caller context are not remotely attested. Data hashes and evidence digests provide identity and integrity checks, not proof that an institution measured or reported truthfully. Repeated testing on a fixed test set can overfit decisions; the planner does not solve statistical study design. Expiry and dependency changes are enforced at reads and resolution, not via a continuous notification service. Clinical validation, confidence-bound decisions, causal experiments, learned test selection, differential privacy, secure aggregation and third-party execution sandboxes remain separate future work.
