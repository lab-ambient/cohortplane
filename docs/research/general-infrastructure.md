# Domain-neutral infrastructure: experiments and optimization

December 4, 2026. The platform is no longer positioned as health-only. Its versioned records, permissions, distributed jobs, evidence and deployment gates apply to data owners across domains. Current model execution remains bounded numeric logistic binary classification. These are separate dimensions: domain-neutral does not mean arbitrary-model support.

## What changed

- Dataset headers accept `record_id` as well as legacy `subject_id`. Distinct-entity and train/test overlap checks remain enforced; wire keys `subjects` and `min_subjects` retain compatibility names.
- The console and independent website use domain-neutral language. Health remains one example, not a required adapter, ontology or service.
- An opt-in NumPy trainer runs behind the existing validation and local policy boundary. Scalar remains the default; evaluation/serving are unchanged. Install the accelerated extra and select the backend in local dataset configuration.
- Auth, project/resource reads, evidence reads and deployment resolution use query-only WAL snapshots. Mutating scheduler/run reads retain write transactions. We have not converted SQLite into a multi-writer or highly available database.

## Reproduction and environment

Apple M5 Max, 18 CPU cores, 64 GiB RAM, macOS arm64, Python 3.12 and NumPy 2.5.5. BLAS thread-limit environment variables are set before imports; actual BLAS topology is not separately instrumented. Tests run on the developer machine with ordinary background services, not an isolated lab. No cloud GPU or paid model API was used. Electricity, package downloads and development-assistant costs are not measured by these benchmarks.

```sh
uv sync --frozen --extra dev --extra agent --extra accelerated
uv run pytest -q
uv run python benchmarks/general.py
```

This downloads three hash-pinned UCI archives into `.state/general-data`, creates disposable projects, runs 36 domain cases plus nine scale cases, and removes temporary credentials and records. It writes aggregate results to `docs/research/results/general-runtime.json`; archive that file first if preserving a historical result. CI reruns the assertions to a separate artifact path without replacing the published timing snapshot.

The recorded run completed this suite in 24.94 seconds. This excludes dependency installation and uses cached data; it is not a prediction for other machines. Source digests identify the executable revision. `code_base` identifies the last commit before the implementation was committed; it is not a claim that the old commit contains the optimized code. Hardware metadata was added from the same host after execution. Historical benchmark files remain separate.

## Production-path numeric performance

Unlike the earlier preloaded kernel microbenchmark, these timings include CSV reads, hashing, parsing, schema checks, policy checks, array conversion and ten local training steps. Imports are warmed. Nine repetitions alternate scalar/NumPy order on identical data. Cache/thermal effects are not fully controlled.

| Records × features | Scalar median | NumPy median | Ratio |
| --- | ---: | ---: | ---: |
| 200 × 2 | 1.024 ms | 0.379 ms | 2.70× |
| 1,000 × 16 | 14.043 ms | 5.492 ms | 2.56× |
| 10,000 × 16 | 140.621 ms | 53.382 ms | 2.63× |

Maximum parameter discrepancy was 2.50e-16, below the 1e-10 conformance bound. Policy refusal, changed data and mismatched evidence context are tested against both backends. These are local training-call speedups, not full-platform or competitor speedups. File parsing remains substantial; a safe version-aware parse cache is future work, not shipped here. Keep a backend stable for a journaled job because tiny floating-point differences can alter exact result digests.

## Cross-domain experiment matrix

Three datasets × three group-split seeds (11, 29, 47) × two site counts (2, 5) × two training partitions (shuffled, label-skewed): **36 complete workflows**. Identical raw feature vectors share a train/test split to reduce duplicate-vector leakage. Hash splitting is not stratified. Standardization is fit only on training records, then clipped to [-10, 10]. For this simulation, preprocessing statistics are shared across sites; this is not a privacy-preserving distributed preprocessing algorithm. Unknown real-world groups can still cross splits because source metadata is limited.

Six FedAvg rounds, ten local epochs, learning rate 0.3, all selected sites, zero initialization, threshold 0.5. Test rows are distributed round-robin across sites. Label skew changes the training distribution only. No hyperparameter search or accuracy-based selection of runs was performed. The majority-class reference is chosen from training labels and evaluated on the same held-out records. Reported means cover six cases per partition; ranges are not independent-population confidence intervals.

| Domain / dataset | Records / features | Shuffled mean accuracy | Label-skewed mean accuracy | Majority baseline |
| --- | --- | ---: | ---: | ---: |
| Health · WDBC | 569 / 30 | 97.84% | 97.84% | 69.30% |
| Document authentication · Banknote | 1372 / 4 | 95.56% | 95.39% | 56.85% |
| Product quality · Red wine | 1599 / 11 | 71.88% | 72.03% | 56.88% |

WDBC uses all 30 features, unlike the earlier two-feature demo; its higher accuracy cannot be attributed to infrastructure improvements. Banknote uses four published wavelet features, not raw-image inference. Red wine converts quality to `quality >= 6`; it does not implement multiclass classification or regression. Repeated wine specimens are grouped by identical features for splitting; this does not guarantee independent producers or batches. None of these datasets establishes real-world clinical, financial, manufacturing or general model validity.

Every case trains through actual control-plane handlers, signed node tasks and local journals, creates a validation plan, records per-site evidence, enables project enforcement and performs local inference. Revoking the cohort then changes inference from HTTP 200 to 503. The gate threshold is deliberately accuracy >= 0 to isolate enforcement from model qualification; a passing gate here is **not** a meaningful quality certificate. Nonzero thresholds, failed per-site checks, expiry, stale datasets, revision invalidation, latest-evidence revocation, RBAC and recovery are covered by the separate evidence tests and public-data lifecycle demo.

## Node-scale workflow

The same banknote split (seed 11) runs at 8, 16 and 32 nodes, three repetitions per size. This is the current protocol maximum, not proof of unlimited scaling. Local Node instances are driven sequentially via TestClient, without WAN, normal idle polling sleep or parallel worker contention. Measured workflow time starts after data preparation/enrollment and covers training through evidence, serving and revocation.

| Nodes | Completed training + evaluation jobs | Median workflow |
| --- | ---: | ---: |
| 8 | 56 | 444.92 ms |
| 16 | 112 | 835.44 ms |
| 32 | 224 | 1663.59 ms |

Together with the domain matrix, **45/45** workflows exercised inference and revocation successfully. These figures describe local orchestration cost, not multi-host parallel speedup.

## Real HTTP concurrency: publish regressions too

Baseline is commit `38ac598` before the read-snapshot change. Same environment, one real Uvicorn process, one simulated enrolled node, authenticated loopback requests, no TLS. Each of 1/8/32 clients sends 25 sequential operations: 80% node-list reads and 20% heartbeat writes. Each version has six repetitions per load, across before/after and reversed after/before runs. This is a closed-loop workload; slow responses reduce request generation, so it does not characterize open-loop overload. There are **12,300 measured requests and zero HTTP errors**, excluding warm-ups and writer-isolation probes.

| Concurrent clients | Before req/s | After req/s | Before read p95 | After read p95 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 555.7 | 552.1 | 1.88 ms | 1.96 ms |
| 8 | 1549.7 | 1487.7 | 7.48 ms | 9.11 ms |
| 32 | 355.2 | 376.9 | 259.61 ms | 247.60 ms |

Throughput values are medians across repetitions; p95 columns are medians of the per-run p95, not a pooled percentile. The one-client and eight-client workloads do not improve; eight-client read p95 regresses. Thirty-two-client throughput improves modestly, but both versions show substantial queuing. No universal throughput win is established. Shared load-generator hardware, connection scheduling and SQLite write serialization remain limitations; this is not a fleet capacity claim.

The demonstrated benefit is read/write isolation: while a separate transaction deliberately holds the writer for 250 ms, median authenticated read time changes from **264.86 ms to 2.91 ms**, across 18 probes per version. A regression test additionally verifies a read returns the last committed snapshot without waiting, rejects writes, and sees committed changes on the next snapshot. Retain this optimization for the isolation guarantee, not a claim that every workload is faster.

Reproduce the matched HTTP experiment without changing the working checkout:

```sh
mkdir -p .state/general-baseline
git archive 38ac598 src | tar -x -C .state/general-baseline
PYTHONPATH="$PWD/.state/general-baseline/src" .venv/bin/python benchmarks/http_load.py --label before --output docs/research/results/http-before.json
PYTHONPATH="$PWD/src" .venv/bin/python benchmarks/http_load.py --label after --output docs/research/results/http-after.json
PYTHONPATH="$PWD/src" .venv/bin/python benchmarks/http_load.py --label after-reversed --output docs/research/results/http-after-reversed.json
PYTHONPATH="$PWD/.state/general-baseline/src" .venv/bin/python benchmarks/http_load.py --label before-reversed --output docs/research/results/http-before-reversed.json
```

## Recovery, equivalence and acceptance

The established regression suite was rerun against this implementation: **20 matched Flower aggregation cases** have a maximum parameter discrepancy of 8.88e-16; **5/5 SIGKILL controller trials** retained completed work and exactly matched uninterrupted models. Failure is injected between rounds. This does not test disk loss, in-flight transaction crash, WAN partitions or HA. Flower comparison exercises its aggregation function with the same local trainer; it is not a full runtime speed comparison.

```sh
uv venv .state/bench-env --python 3.12
uv pip install --python .state/bench-env/bin/python -r benchmarks/requirements.lock
uv pip install --python .state/bench-env/bin/python --no-deps -e .
.state/bench-env/bin/python benchmarks/regression.py
uv run python scripts/publish_results.py
```

The backend suite contains 27 tests, including evidence expiration, source changes, permission isolation, signature/lease behavior, idempotency, cancellation, refused outputs, entity leakage, vector/scalar conformance and read-snapshot isolation. Browser acceptance checks five website pages, domain selection, generated result views, existing console journeys and evidence forms at 320/390/1440 widths. Container and MCP acceptance remain part of verification. These checks establish the documented behaviors, not a security certification or proof that every failure mode has been exhausted.

## Data attribution

All three UCI dataset pages specify CC BY 4.0. Archive URLs, SHA-256 values, selected files and every aggregate case are recorded in the raw report. Raw records are not published in this repository.

- Wolberg, Street and Mangasarian, *Breast Cancer Wisconsin (Diagnostic)*. [UCI source](https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic), DOI 10.24432/C5DW2B.
- Volker Lohweg, *Banknote Authentication*. [UCI source](https://archive.ics.uci.edu/dataset/267/banknote+authentication), DOI 10.24432/C55P57.
- Cortez, Cerdeira, Almeida, Matos and Reis, *Wine Quality*. [UCI source](https://archive.ics.uci.edu/dataset/186/wine+quality), DOI 10.24432/C56S3T. Only the red-wine file is used.

## What remains

General ONNX/PyTorch execution adapters, continuous drift detection, verified cohort queries, confidence-bound gates, secure aggregation, differential privacy, fair competing-runtime load tests, multi-host networking, sustained-load capacity, fleet scheduling and HA are not implemented or proven by this release. The next performance work should instrument the observed 32-client queuing and repeated parsing before raising limits or rewriting the platform in another language.
