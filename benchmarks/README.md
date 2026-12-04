# Architecture experiments

These scripts test hypotheses rather than assume Cohortplane is superior. They do not modify production runtime dependencies or existing workspaces. Temporary controllers, credentials, datasets and Go binaries are removed after execution. Only aggregate measurements are written to `docs/research/results/`.

## Reproduce

The recorded run used macOS arm64 (Apple M5 Max), Python 3.12.13, Go 1.26.5, NumPy 2.5.5 and Flower 1.45.0. Install Go and uv first. The dependency snapshot reflects that platform; other OS/toolchain results must be labeled separately.

```sh
uv venv .state/bench-env --python 3.12
uv pip install --python .state/bench-env/bin/python -r benchmarks/requirements.lock
uv pip install --python .state/bench-env/bin/python --no-deps -e .
.state/bench-env/bin/python benchmarks/run.py
.state/bench-env/bin/python benchmarks/control.py
uv run pytest -q tests/test_platform.py
```

`run.py` downloads UCI WDBC from its primary source and enforces its SHA-256. It runs nine timed repetitions after warm-up for three numeric workloads, checks equivalence against the production kernel, and runs 20 matched training cases against Flower's installed `flwr.server.strategy.aggregate.aggregate`. Flower telemetry is disabled. Thread-limit environment variables are set before importing NumPy; actual BLAS execution topology is not instrumented.

The Flower comparison exercises the actual aggregation function with the same production local trainer, not the full Flower runtime. Cohortplane cases use real API handlers and durable SQLite through FastAPI TestClient. Their durations are not comparable framework overhead measurements: the Flower path has no matching authentication, persistence or transport. Centralized training is a numerical reference, not a privacy-equivalent deployment.

`kernel.go` is a benchmark-only preloaded numeric loop. It is not a replacement node, policy engine, data validator, SDK or scheduler. Go timing excludes compilation, JSON decoding and process startup; the separate process-total field includes decode, warm-up, nine trials and output. Python/NumPy training times exclude imports, file loading and array conversion. All variants initialize weights, run ten full-batch steps with learning rate 0.5 and clamp parameters to [-20, 20]. Python and NumPy measurement order alternates; Go runs afterward, so thermal/order effects are not controlled completely. No speedup is an end-to-end platform speedup.

`control.py` starts a separate real HTTP gateway on an unused loopback port and drives two Node instances synchronously. Five pairs compare uninterrupted runs with SIGKILL after round one. Restart health checks are included in recovery time. Node idle polling delay is intentionally absent. This does not test a mid-transaction crash, node crash, lease expiry, network partition, disk loss or high availability. The two paths always run in normal-then-fault order. A process restart time is not an availability SLA.

Outputs retain every timing sample, partition seed, site count, metric and parameter discrepancy. Five seeds repartition the same training records against one fixed test set; they are not five independent clinical validations. Assertions fail if any numerical comparison or recovery invariant breaks. The scripts overwrite the two aggregate reports; archive previous results before rerunning if you need them.

## Domain-neutral production-path suite

See [the full method and reproduction commands](../docs/research/general-infrastructure.md). `general.py` runs 36 public-data domain cases, nine scale cases and scalar/NumPy production-call timing. `http_load.py` measures authenticated real HTTP reads/writes against an isolated source snapshot or the current tree. Run the four before/after scripts sequentially to avoid benchmark interference. `regression.py` reruns 20 Flower aggregation checks and five controller crash trials into a new report. `scripts/publish_results.py` derives website aggregates directly from those reports. These scripts overwrite their named outputs; preserve historical snapshots explicitly. No timing assertion is used in CI, only correctness and protocol assertions.

## Paired methods and equivalent policy rules

`method_comparison.py` executes actual Flower FedAvg/FedAdam strategies against the byte-identical site files generated for Cohortplane, plus centralized gradient descent at the same training-pass budget. `policy_comparison.py` executes Cohortplane decisions and MLflow validation against equivalent rules; the metadata adapter is explicitly custom code. Install the isolated comparison lock and follow [reproduction and attribution](../docs/research/fair-comparison.md). Neither script ranks unmatched runtime timings.

### Evidence lookup scaling

`uv run --extra dev --extra accelerated python benchmarks/evidence_lookup.py` compares the previous history scan with indexed selection through the same authenticated in-process decision route. It uses synthetic fixtures, alternating order and 30 measured requests per size, plus separate batch-write trials. Results go to `.state/evidence-lookup.json`; no website data is changed. This is an internal optimization experiment, not a competing-product benchmark. See [the measurements and tradeoffs](../docs/research/optimization-plan.md).
