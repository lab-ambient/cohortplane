# Architectural position and verified strengths

Updated December 6, 2026 against executable code and the official references below. This is a scoped architecture review, not a complete competitor deployment benchmark. Cohortplane has useful built-in choices; no exclusive algorithm, overall speed lead or security superiority has been established.

## What the architecture actually gives a user

| Mechanism | Concrete benefit | Comparison and boundary |
| --- | --- | --- |
| Evidence applicability is a deployment primitive | A scoped model must retain acceptable evidence for its measurement/cohort definitions, recorded data versions and selected sites. The node resolves the deployment on each prediction. | A built-in integration rather than just a model approval label. MLflow exposes registry/validation facilities; equivalent policy and serving integration is possible. Our MLflow-adapter experiment already matches our decisions. |
| One database snapshot for deployment and evidence state | Deployment status, dependency state and latest evidence are read together during resolution, avoiding a separately replicated policy-data view on this path. | OPA also supports supplying current request input; it is not inherently stale. Snapshot correctness is relative to committed control-plane metadata. Token authentication is separate, and this is not a transaction spanning the remote prediction. |
| Indexed latest-evidence selection | Large evidence histories no longer need to be decoded for every scope decision. | Standard database indexing, not new research. The local 10,000-record median changes from 92.015 to 2.617 ms; writes/storage cost more. No competitor latency was measured. |
| Signed, bounded tasks and node-side policy | Nodes verify task identity, expiry and model digest and recheck local policy and dataset bytes on execution/retry. Remote tasks cannot name arbitrary executable programs in the current contract. | This narrow runtime is easier to delimit, but only supports bounded numeric kernels. FLARE also has site-local policies and authorized custom code. Neither signed tasks nor local policy is unique to Cohortplane. |
| Per-site and pooled acceptance criteria | A passing pooled score cannot conceal a selected site that fails its configured rule. The decision records explain the block. | Demonstrated by tests, not a novel statistical method. An equivalent explicit policy or MLflow adapter also passes. |
| Evidence, jobs and deployment explanations in one product | Operators can inspect why a particular scoped deployment is blocked and launch scoped validation using the same service. | Potential integration convenience. No controlled study yet establishes fewer operator hours or lower total cost. |

Code anchors: [deployment resolution](../../src/cohortplane/control/api.py), [node prediction](../../src/cohortplane/node/serving.py), [evidence decisions](../../src/cohortplane/control/evidence.py), [SQLite snapshot and index](../../src/cohortplane/control/store.py), [task verification](../../src/cohortplane/node/runtime.py). Tests: `tests/test_evidence.py`, `tests/test_evidence_lookup.py`; measured reports: [paired methods](fair-comparison.md), [local optimization and costs](optimization-plan.md).

## Where the differentiation sits

The strongest current proposition is a **ready-made evidence-to-serving workflow for small, self-hosted distributed model projects**. This sits below UI, in data contracts and request enforcement. It is an integration-level architectural difference, not a fundamental algorithmic advantage or a defensible technical moat on its own.

Flower and FLARE are broader execution platforms. It is inappropriate to use our narrower feature set as evidence of superior performance or security. MLflow and OPA address parts of the workflow and can be integrated to implement equivalent rules; the total engineering and operating cost of doing so remains to be measured. Cohortplane currently does not ship adapters that run Flower/FLARE or arbitrary MLflow models.

## Conditions that limit every claim

- Evidence gating applies to scoped deployments. Legacy unscoped deployments remain possible unless project governance requires evidence; fresh projects must not be described as universally governed by default.
- Node heartbeat data is the controller's view of dataset versions and declared context. The serving node checks current local bytes on each scoped prediction. Optional one-use cross-node confirmations request current remote hashes with bounded reply ages; without that option, unreported remote changes wait for heartbeats. Changes after confirmation can still pass inside the freshness window. See [cross-node freshness](../cross-node-freshness.md). Offline checks use a 120-second heartbeat threshold.
- The request uses a read snapshot. Changes committed after it begins may affect the next request, not the current in-flight prediction. No global atomic revocation across remote execution is claimed.
- Central resolution adds a request-time network dependency. Controller/network failure makes managed prediction unavailable; there is no offline availability claim or implemented high-availability cluster.
- Definitions and provenance are operator-declared. Hashes detect byte changes; they do not attest truthful measurement semantics. No differential privacy, secure aggregation or regulatory certification follows from data staying local.
- Training remains bounded binary logistic regression over numeric tables. Evaluation and serving also support administrator-provisioned, hash-pinned fixed-shape ONNX binary classifiers; arbitrary ONNX training is not implemented. Current SQLite storage is single-writer. General model execution, multi-controller HA and production-scale coordination remain gaps.
- The audit hash chain is local and not externally anchored; a privileged database owner can rewrite it. It is not tamper-proof attestation.

## Why not rewrite the core language now?

The measured bottleneck was decoding the entire evidence history, not an inherently slow Python computation. An indexed lookup changes the work required. A Rust/Go rewrite would not by itself remove the scan, heartbeat lag, controller dependency or integration gaps. Keep Python at the API/control boundary until profiles identify CPU-bound work that merits a native component; preserve the existing NumPy path for bounded training. This is an engineering judgment based on the measured bottleneck, not a cross-language benchmark result.

## Release scope

The user authorized publication of the verified code optimization and accurate architecture explanation after the earlier local-only experiment. Publish these as current capabilities and internal measurements, with their costs. This authorization does not establish an external performance win. Keep future selective-revalidation, full-stack performance and operator-effort claims behind the prospective gates in the optimization plan.

GitHub Pages publishes only the public showcase. The runtime changes are released in the GitHub source and verified with tests/containers; this is not a hosted production API deployment.

## Official comparison sources

- [MLflow registry workflow](https://mlflow.org/docs/latest/ml/model-registry/workflow/): model versions, tags and aliases; a loaded model is used by the calling inference workload. This is not evidence that all MLflow integrations lack runtime policy.
- [OPA external data](https://www.openpolicyagent.org/docs/external-data): policy data can arrive in current request input or via replication. Freshness depends on integration; our single-snapshot route is compared with replicated metadata only when that is the chosen baseline.
- [OPA performance](https://www.openpolicyagent.org/docs/policy-performance): indexing is an established policy optimization and belongs in a competent baseline.
- [FLARE site policy management](https://nvflare.readthedocs.io/en/main/user_guide/admin_guide/security/site_policy_management.html): sites control resource, authorization, privacy and logging policy.
- [Flower audit logging](https://flower.ai/docs/framework/main/en/how-to-configure-audit-logging.html): the documented audit-logging feature is Enterprise. Our Apache-2.0-licensed local audit log is a packaging difference, not equivalent enterprise identity/audit functionality or security assurance.
