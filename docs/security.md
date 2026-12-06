# Trust and security boundaries

This release is intended for development and controlled research networks with trusted node operators. It has not undergone an independent security audit or clinical validation.

## Implemented controls

- Opaque, high-entropy bearer credentials are stored as SHA-256 hashes. Node credentials are separate from owner/project credentials. No token is accepted through an identity header, query parameter or cookie.
- Project reads and mutations enforce reader/operator/admin roles. Owner access is installation-wide. Node credentials can only act on their own node's jobs and authorized deployments. Revocation is checked on every request.
- Local inference uses a separate credential. Features stay inside its request handler and are not included in control-plane calls. Each prediction resolves the deployment and fails closed on revocation or controller unavailability.
- Task envelopes are Ed25519-signed and tied to an enrolled node, project and expiry. Dataset bytes and model specs are hashed and pinned. TLS is still required for remote communication; signatures do not encrypt tasks or credentials.
- Local policy independently gates operations, minimum distinct subjects, records and weight export. The stricter local/task cohort threshold wins.
- No user-supplied executable code, pickle, shell command or container image is accepted. Numeric kernels have explicit shape, value, row and work limits.
- Completion schemas reject unknown fields, non-finite values, mismatched dataset versions, invalid confusion counts and unexpected weight exports. Duplicate identical completion is accepted once; divergent replay fails.
- API inputs are bounded; SQL uses parameters. Browser rendering escapes dynamic text, serves scripts locally, uses a CSP and refuses cross-origin mutations. Browser credentials are in sessionStorage; an XSS flaw would still expose them.
- Controller database and node journals are owner-readable files. Credential files are written with exclusive creation and mode 0600. Encryption at rest belongs to the storage operator.

## What these controls do not establish

A minimum cohort size is not differential privacy. Repeated aggregates can support differencing attacks; weights can leak training information. Secure aggregation, noise accounting, query privacy budgets and malicious-client-resistant federation are not implemented. The coordinator sees each node's permitted result and weight update. Only connect datasets whose owners authorize that disclosure.

A signed task proves what the trusted controller issued, not that the computation is clinically appropriate. A bearer-authenticated result identifies its node but does not prove honest execution. Hardware attestation and verifiable computation are not implemented.

Raw records remain local under this protocol; that does not prevent a compromised operator, node process, filesystem or host from reading them. The trusted built-in kernel and opt-in administrator-provisioned ONNX runner are not arbitrary-code sandboxes. ONNX artifacts are hash-pinned and structurally restricted; see [ONNX model boundaries](onnx-models.md). Containers reduce operational exposure but do not provide a separate VM boundary.

Hash-chained audit events detect edits when compared with an independently retained checkpoint. An administrator who controls the database can rewrite an entire chain. External append-only storage and signed export anchoring are not implemented.

## Before sensitive or multi-institution deployment

Perform an independent security review, define the disclosure agreement, establish identity and key lifecycle requirements, enforce TLS and network restrictions, use encrypted volumes and backups, and decide whether stronger privacy mechanisms are necessary. No HIPAA, GDPR, clinical-device or institutional compliance claim is made by this repository.

The local Compose demonstration uses explicit development HTTP on its internal network. Do not expose those ports publicly without an appropriately configured TLS/authentication perimeter. The bootstrap owner credential is powerful: use project-scoped credentials for SDKs and agents.

## Evidence trust

[Evidence governance](evidence.md) does not attest measurements, cohort membership or node honesty. Context IDs are trusted declarations. Project enforcement is opt-in for backward compatibility; require evidence to block unmanaged deployments. Content digests are not clinical proof.

Scoped predictions check the serving node’s local dataset bytes against accepted evidence before inference. This point-in-time local check does not attest a dishonest node. Optional [cross-node confirmations](cross-node-freshness.md) additionally request fresh remote hashes before one authorization; remote changes after a confirmation can still pass within the configured window. Without that option, remote changes still depend on heartbeats. See [local freshness](local-freshness.md) for the original experiment.
