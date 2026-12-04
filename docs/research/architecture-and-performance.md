# Architecture, language choice and measured evidence

December 4, 2026. This report evaluates the shipped design, not a future platform. [Raw algorithm/kernel results](results/architecture-benchmark.json), [raw restart results](results/controller-recovery.json), [reproduction instructions](../../benchmarks/README.md).

## Decision

Keep Python for the control plane and ML integration for now. Optimize the numerical boundary with vectorized/native libraries before considering a rewrite. A Go node supervisor may eventually make distribution and resource control easier, but no deployed Go node or Rust runtime exists. The Go implementation here is only a matched computation experiment.

Cohortplane does not introduce a new federated topology or learning algorithm. Today it is a deliberately restricted control plane and integrated workflow, not a generally superior alternative to Flower, NVIDIA FLARE or OpenFL. Experiments demonstrate numerical correctness, a specific recovery guarantee and an optimization opportunity; they do not establish a competitive performance win.

## Actual architecture differences

| Layer | Cohortplane today | Established alternatives | Consequence |
| --- | --- | --- | --- |
| Topology | One controller, outbound polling nodes; raw datasets stay local | Flower uses a coordinating SuperLink and SuperNodes; OpenFL has aggregator/collaborators | Data locality and hub-and-spoke topology are shared, not novel. |
| Execution | Preinstalled bounded logistic kernel, strict numeric schemas, local policy; no API-submitted arbitrary programs | Flower separates long-lived infrastructure from ServerApp/ClientApp execution; FLARE has job processes and pluggable Controllers/Executors | Smaller supported execution surface, but far less model flexibility. This is not proof of stronger security. |
| Task identity | Signed node-bound leases, model digest, pinned dataset bytes, scoped credentials | Mature frameworks also offer identity, policy and provenance mechanisms | The combination fits our workflow; individual mechanisms are not unique innovations. |
| State | SQLite WAL, immutable model records, explicit jobs/rounds, audit chain | Broader runtimes support more deployment and execution configurations | Simple single-host operations; one writer and no controller HA. |
| Product organization | Nodes → runs → per-site evaluation → model lineage → local serving, exposed through console/API/SDK/CLI/MCP | Framework applications can implement similar workflows | Integrated defaults are the proposed product benefit. No user study yet proves lower setup or investigation time. |

Primary architecture sources: [Flower](https://flower.ai/docs/framework/explanation-flower-architecture.html), [NVIDIA FLARE](https://nvflare.readthedocs.io/en/main/system_architecture/system_architecture.html), [OpenFL](https://openfl.readthedocs.io/en/latest/). FLARE explicitly separates parent and job processes and supports pluggable execution. Do not describe it as merely a training script or claim only Cohortplane decouples control and execution.

## What the current boundaries buy us

- **Repeatable interpretation:** pinned data and model versions let operators identify the inputs behind a result. They do not remove statistical bias or verify the operator's scientific labels.
- **Explicit local permission:** the node refuses prohibited training or weight export, and the controller rejects malformed result schemas. This controls supported protocol output, not information leakage through permitted weights.
- **Durable progress:** completed round jobs survive the tested controller restart. Idempotent acceptance prevents double aggregation; it does not promise exactly-once computation. A retried node can recompute before comparing its journaled digest.
- **Cohort consistency:** a missing selected node prevents a round from silently completing on a different cohort. This favors explicit study membership at the cost of availability; stragglers can block the run.
- **One workflow:** registered versions connect evaluation and deployment. Usability superiority remains a hypothesis until measured with users.

These are real benefits of this implementation. No cross-framework test has shown that competitors lack them.

## Experiment 1: does the language require a rewrite?

Apple M5 Max, macOS arm64; Python 3.12.13, NumPy 2.5.5, Go 1.26.5. Deterministic synthetic data, float64, ten full-batch logistic steps, identical clipping and learning rate. Nine timed trials after warm-up; medians shown. Every implementation was checked against production `execute`, with maximum absolute parameter discrepancy below 1e-10.

| Rows × features | Python scalar loop | NumPy vectorized | Go scalar loop | Python / NumPy compute ratio |
| --- | ---: | ---: | ---: | ---: |
| 200 × 2 | 0.742 ms | 0.068 ms | 0.010 ms | 10.9× |
| 1,000 × 16 | 9.192 ms | 0.267 ms | 0.216 ms | 34.4× |
| 10,000 × 16 | 90.888 ms | 1.458 ms | 2.204 ms | 62.3× |

These are preloaded **kernel** timings, excluding imports, file validation/loading and deployment overhead. Go compilation/startup/decoding is excluded from the Go kernel figure. NumPy uses compiled numeric operations, not a Python loop disguised as `numpy.vectorize`. See [NumPy's explanation](https://numpy.org/doc/stable/user/whatisnumpy).

Go wins the smallest workload, while NumPy wins the largest tested workload. The result does not support “Go is always faster” or “Python must be replaced.” It supports removing Python element-by-element loops from the numerical hot path. Prototype implementations have not been installed into the production kernel. Policy checks, finite-value validation, dataset digests and parameter bounds must remain when adding acceleration.

## Experiment 2: is our learning algorithm better than Flower?

No advantage was found. UCI WDBC: 406 fixed training records and 163 fixed held-out records, two fixed-transform features. Twenty cases: two/five simulated sites × IID/label-sorted partitions × five partition seeds. Six FedAvg rounds, 15 local steps per round, rate 0.5, zero initialization, no client sampling. Cohortplane used its real handlers, scheduler, SQLite state and local kernel. The comparator used Flower 1.45.0's installed aggregation function with exactly the same local kernel and record weighting.

| Sites | Partition | Cohortplane mean accuracy (range across partitions) | Mean log loss | Flower result |
| --- | --- | ---: | ---: | --- |
| 2 | iid | 84.05% (84.05–84.05%) | 0.3780 | Same within floating-point tolerance |
| 2 | label_skew | 80.12% (79.75–80.98%) | 0.4098 | Same within floating-point tolerance |
| 5 | iid | 84.05% (84.05–84.05%) | 0.3784 | Same within floating-point tolerance |
| 5 | label_skew | 78.90% (78.53–79.14%) | 0.4293 | Same within floating-point tolerance |

Largest parameter difference: 8.88e-16. Centralized training with the same 90 total local-step count reached 84.05% accuracy on this fixed test set. Centralized access has different data-governance assumptions; it is a numerical reference, not a deployment recommendation.

The label-skewed cases perform worse for both aggregators. Renaming the control plane or changing its implementation language does not solve non-IID optimization. These seeds repartition one training set, so the ranges are not confidence intervals over independent clinical populations.

This is **algorithm-equivalence**, not a full Flower Deployment Runtime benchmark. We do not compare the logged Cohortplane durable-handler duration with the direct Flower aggregation-loop duration: they execute different infrastructure and security work. Full Flower/FLARE/OpenFL throughput, network cost, memory, setup time and fault behavior were not measured.

## Experiment 3: does durable recovery actually work?

Five trials ran a real separate HTTP controller and two local Node instances. After the first of six rounds, the controller received SIGKILL and restarted on the same database. Nodes then resumed work without recreating the experiment.

- 5/5 runs completed all 12 node jobs.
- Both already-completed jobs remained recorded in each run.
- All five final models exactly matched the uninterrupted counterpart.
- Median restart-to-health time was 151.6 ms on this machine, including polling used to detect readiness.

This is a between-round controller process failure on loopback, not a disk failure, in-flight transaction crash, node failure, network partition, autoscaling or HA test. Nodes were driven synchronously, without the normal idle polling delay. Five successes do not establish an availability SLA or superiority over another framework.

The 14 platform tests also passed, including lease expiry, signatures, idempotent completion, cancellation, policy denial, data changes and raw-result rejection. Passing these tests is correctness evidence, not a security certification.

## Bottlenecks before a language migration

1. `Store.tx` always opens `BEGIN IMMEDIATE`, including read-oriented access. This reserves SQLite's single writer; a faster language would preserve the contention. Separate truly read-only paths, then load-test before choosing Postgres.
2. `Node.once` sends a heartbeat and reloads/hashes datasets on each pass. `execute` loads them again. Introduce an explicit version-aware cache without skipping digest validation or silently accepting changed records.
3. Idle nodes sleep for two seconds. Long-polling or bounded adaptive backoff can reduce dispatch latency and idle request volume; a Go rewrite with the same loop would not.
4. Training waits for every selected node. Define explicit cohort/quorum semantics before adding straggler policies; silently dropping a site changes the experiment.
5. Current contracts cap runs at 32 nodes, 32 features and 10 rounds, with 10,000 records per dataset and bounded numerical work. No large-federation capacity claim is justified.

## Recommended target, with implementation status

```mermaid
flowchart LR
  U[Console / SDK / CLI / MCP] --> C[Python control plane]
  C --> S[Versioned study and run state]
  C --> N[Node supervisor]
  N --> K[Trusted numeric kernel]
  N -. proposed adapter .-> F[Flower / FLARE execution]
  K --> D[Local datasets]
  F --> D
```

The solid high-level boundaries exist today. A richer study/cohort object model, generic engine adapters and a Go supervisor are proposals. Keep engine contracts language-neutral; moving a process across that boundary should not change project permissions, input versions or result semantics.

Recommended sequence: vectorize trusted numeric kernels with conformance tests; measure read/write contention and polling; add one real execution-engine adapter with isolated worker lifecycle; then consider a Go supervisor if binary distribution, memory or cancellation behavior is an observed requirement. Rust is also possible for a narrowly isolated native component, but no Rust experiment was run and there is no evidence here to justify a full Rust rewrite.

## What would establish a competitive advantage next?

A paired full-runtime benchmark must use the same model math, sites, hardware, security features and persistence guarantees. Measure p50/p95 dispatch and completion, bytes, peak RSS/CPU, restarts and result correctness at increasing concurrent workloads. Include non-IID cohorts and unavailable sites. A separate task study should measure time to first successful run and time to explain a failed site, with repeated participants and controlled task order. Publish all configurations and failures. Until then, product convenience and lower operational effort are goals, not measured wins.
