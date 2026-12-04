# Architecture

Cohortplane separates control state from data and computation. It is independent of Somafold and EveryApp. The initial distribution is one Python package with import boundaries and separate entry points, plus an independently usable TypeScript client. Sharing contracts does not require sharing a database or process.

```mermaid
flowchart LR
    UI[English console] --> API[Authenticated gateway]
    SDK[SDK / CLI / MCP] --> API
    API --> DB[(Control metadata and audit)]
    A[Node A] -->|claim / heartbeat / aggregate| API
    B[Node B] -->|claim / heartbeat / aggregate| API
    A --- DA[(Private dataset A)]
    B --- DBB[(Private dataset B)]
    APP[Client application] -->|authorized prediction| IA[Node-local inference]
    IA -->|resolve deployment| API
```

## Code boundaries

| Module | Responsibility | Forbidden responsibility |
| --- | --- | --- |
| `contracts.py` | Strict schemas, model digest, capability registry | Framework, storage, raw data loading |
| `identity.py` | Ed25519 signing and verification | Access policy |
| `control/store.py` | Transactions, durable state, credential hashes, audit | Numerical kernels |
| `control/service.py` | Scheduling, immutable snapshots, aggregation, round progression | Opening node data files |
| `control/api.py` | Bearer identity, project roles, HTTP routes, console assets | Executing submitted programs |
| `node/kernels.py` | Bounded trusted evaluation and training | Network access |
| `node/runtime.py` | Local policy, dataset checks, polling, result journal | Controller database access |
| `node/serving.py` | Authenticated local inference | Uploading features to control plane |
| `sdk.py`, `sdk/typescript` | HTTP client contracts | Bypassing authorization |
| `agent.py` | Optional stdio MCP adapter | Direct database access |

Evaluation, Federation and Serving are built-in capability modules. The registry defines their operations; project installation state gates creation, claims, result ingestion and serving resolution. They are not isolated third-party app containers. Dataset owners separately allow evaluation, training, weight export and serving. This distinction is explicit in the console.

## Durable state machine

A run starts with an immutable model specification, selected node IDs and each node's advertised dataset digest and provenance. Each node receives one queued job per round. A SQLite `BEGIN IMMEDIATE` claim transaction admits at most one active lease per node. Signed leases bind node, project, run, job, round, model, dataset, parameters and deadline.

Jobs move `queued → leased → succeeded`; execution failures and lease expiry requeue up to three attempts, then fail. Policy and invalid-data failures fail immediately. Runs with a failed job require an explicit retry. Retrying resets failed jobs; completed jobs are retained. Cancellation invalidates queued and leased jobs; late results are rejected. Cancellation does not kill an already-running numerical kernel mid-loop; its bounded output cannot be accepted after cancellation.

Leases last 120 seconds; the renewal API extends the controller's acceptance deadline. Built-in kernels are bounded and do not need periodic renewal. Expiry recovery runs on node claims and run reads. An entirely idle network has no background reaper; the next claim/read recovers durable state.

Evaluation sums compatible confusion counts and loss sums, then divides by total records. It does not average percentages across nodes. Training waits for all selected nodes in a round, weights local updates by training record count, and enqueues the next round atomically. Final weights become an immutable registered model. A permanently unavailable selected node prevents completion until it returns or the run is cancelled; no silent partial federation.

## Storage and deployment

The supported controller is a single instance with a local SQLite WAL volume. Node datasets and journals are independent. Compose supplies separate control, A and B volumes; runtime nodes never mount control state or each other's data. Only the gateway and optional local inference ports bind to loopback. Bootstrap is trusted setup code with access to all new demo volumes; it is not a runtime worker.

Horizontal controller replicas, Postgres migration, shared job queues and Kubernetes scheduling are production extensions, not implemented capabilities. Remote nodes can connect via HTTPS to one controller without inbound ports.

## Evidence governance

The [evidence subsystem](evidence.md) adds a protocol/core/HTTP adapter boundary above existing runs and local serving. Definitions and scopes bind signed jobs; completed evaluations generate evidence transactionally. Project governance is checked during deployment resolution; scoped deployments also require eligible evidence. Unscoped deployments remain possible unless governance requires evidence. Checks use the controller snapshot and reported node metadata, not remote attestation or cancellation of in-flight predictions.

## Read concurrency and numeric execution

Authenticated read-only endpoints use `Store.read`: a WAL snapshot with `query_only=ON`, without reserving the SQLite writer. Mutation routes, job claims, completions and run reads that reap expired leases retain `BEGIN IMMEDIATE`. This preserves atomic state changes; SQLite remains a single-writer database and there is no HA claim.

Local dataset configuration selects the scalar or optional NumPy trainer after shared validation. The vector module accepts validated numeric rows, not arbitrary remote code. Core scheduling/evidence semantics are independent of the example domain. See [measured results](research/general-infrastructure.md), including mixed-load regressions.
