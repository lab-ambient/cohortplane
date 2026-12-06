# Implemented scope and production gates

The repository provides a working, self-hosted evidence and deployment control plane for distributed model research. It is not a completed enterprise deployment. The boundaries below prevent architectural ambition from being mistaken for implemented functionality.

| Area | Implemented | Remaining production / expansion work |
| --- | --- | --- |
| Gateway | Project RBAC, node identity, revocation, strict API, browser console | SSO/OIDC, MFA, expiring user sessions, external rate limiting integration |
| Execution | Signed leases, atomic claims, retries, idempotency, cancellation, persistence | Dedicated scheduler, quotas, fleet autoscaling, GPU scheduling |
| Data boundary | Node-local paths, pinned hashes, local policy, schema/entity checks | Cross-site entity deduplication, source connectors, richer data contracts |
| Models | Immutable logistic versions and hash-pinned, administrator-provisioned ONNX binary classifiers | Multiclass, general PyTorch execution and independently reviewed runners |
| Evaluation | Per-node counts, pooled metrics, test splits, provenance | Additional tasks, confidence intervals, subgroup/privacy-aware reporting |
| Evidence | Versioned measurement/cohort declarations, applicability scopes, per-site and pooled criteria, expiry/revocation, dependency graph, budgeted plans, project-wide serving enforcement | Verified cohort queries, attestation, learned test selection, statistical study design, clinical validation |
| Training | Real multi-round FedAvg of bounded logistic models; optional NumPy acceleration | Secure aggregation, differential privacy, robust aggregation, deep-model training |
| Serving | Authorized node-local binary inference, deployment revocation and pre-prediction local dataset hash checks | Autoscaling, latency budgets, batching, model rollout policies |
| Apps | Enforced built-in capability modules | Independently deployed third-party applications and sandboxed plugins |
| Agents | Optional read-only MCP; explicit opt-in writes | Hosted OAuth MCP and per-tool consent system |
| Operations | CLI, SDKs, Compose, backups, tests, audit chain; read-only WAL snapshots and indexed latest-evidence selection | HA database, managed cloud, external audit anchoring and independent security review |

The first release deliberately executes no arbitrary remote code. Adding general runners requires a new threat model and actual isolation, not simply a plugin loader. Data residency alone does not provide privacy guarantees. All implemented primitives are open source; no core security capability is removed to create a paid tier. Managed hosting, enterprise identity and operations could form a later commercial service but are not shipped services today.
