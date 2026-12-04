# Fair comparison and data ownership

December 4, 2026. Experiments authored and run by Lab Ambient. These are self-reported, reproducible measurements, not an independent audit or a claim that Cohortplane wins overall.

## Attribution before interpretation

| Item | Origin / author | What we may claim |
| --- | --- | --- |
| WDBC records and labels | Wolberg, Street and Mangasarian, via UCI | We ran experiments on this public dataset; we did not collect it. |
| Banknote Authentication records and labels | Volker Lohweg, via UCI | Public wavelet features, not our proprietary images or dataset. |
| Wine Quality records and labels | Cortez, Cerdeira, Almeida, Matos and Reis, via UCI | Public red-wine records; our experiment maps quality >= 6 to a binary target. |
| Split rules, runners, configurations and reports | Lab Ambient | Our experiment design and measurements; not the source dataset or independent certification. |
| FedAvg, FedAdam and NumPy | Established algorithms and external implementations | We implement FedAvg and use NumPy; we did not invent these algorithms or libraries. |
| Flower FedAvg / FedAdam implementation | Flower 1.45.0 installed package | Actual `FedAvg.aggregate_fit` / `FedAdam.aggregate_fit` are executed. |
| Synthetic policy inputs and explicit reference adapter | Lab Ambient | Our test fixtures and integration code, not real user/production data. |
| MLflow metric validator | MLflow Skinny 3.18.0 installed package | Actual validation API; the metadata mapping is our custom adapter. |
| Scheduling, evidence records and deployment integration | Cohortplane / Lab Ambient | Implemented workflow, not proof that competitors cannot implement the same behavior. |

All three public datasets are CC BY 4.0. Source links and attribution: [WDBC](https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic), DOI 10.24432/C5DW2B; [Banknote](https://archive.ics.uci.edu/dataset/267/banknote+authentication), DOI 10.24432/C55P57; [Wine Quality](https://archive.ics.uci.edu/dataset/186/wine+quality), DOI 10.24432/C56S3T. Archive checksums and files are pinned in the raw report. We publish aggregate results and reproducible code, not third-party source records.

## Question 1: does Cohortplane improve predictive quality?

**No predictive improvement over matched Flower FedAvg was found.** All 36 paired cases agree within floating-point tolerance. The largest parameter discrepancy is 4.44e-16. Cohortplane runs its actual control-plane handlers, signed tasks, node journals and registered model workflow. The comparator executes Flower's actual installed strategy code with exactly the same local trainer and byte-identical site files.

Four methods are evaluated on each case:

1. Cohortplane's record-weighted FedAvg implementation.
2. Flower 1.45.0 official FedAvg strategy.
3. Flower 1.45.0 official FedAdam strategy.
4. Centralized full-batch gradient descent, implemented by reusing the same local trainer on pooled records.

The matrix is three public datasets × seeds 11/29/47 × 2/5 sites × shuffled/label-skewed training partitions: **36 paired cases, 144 method evaluations**. Same initialization (zeros), features, labels, held-out samples, float64 arithmetic, threshold 0.5, clipping, and local optimizer. Each method makes 60 passes over each training record: six rounds with ten local epochs for federated methods; six sequential ten-epoch calls on pooled training records for centralized training. Local learning rate is 0.3. All clients participate, no failures or subsampling.

FedAdam uses fixed server eta=0.1, beta_1=0.9, beta_2=0.99 and tau=1e-9. `eta_l=0.3` is supplied to the strategy; actual local training is controlled explicitly by the shared trainer at 0.3. All configurations were fixed before the first run; **no method receives a tuning search**. Equal zero tuning budget and matched data exposure do not establish each algorithm's best attainable performance. The results are configuration-specific, not a best-tuned leaderboard.

Same machine: Apple M5 Max, 18 CPU cores, 64 GiB RAM. BLAS thread-limit variables are set before importing numerical libraries. Runs are sequential in the same environment; no GPU. This comparison publishes quality metrics only. It does **not** rank speed between Cohortplane's persistent workflow and Flower's strategy calls, since those do not do equivalent infrastructure work. Flower simulation/deployment runtimes, transport, orchestration, security and persistence are outside this comparison.

## Measured quality

Means below cover 12 paired configurations per dataset. The website also shows observed accuracy ranges, log loss and Brier score. Raw reports retain each seed, site count, partition, metric and file hash. These configurations reuse overlapping records and are not independent clinical/production samples; no statistical significance or confidence interval is claimed.

| Public dataset | Cohortplane FedAvg | Flower FedAvg | Flower FedAdam | Centralized GD |
| --- | ---: | ---: | ---: | ---: |
| wdbc | 97.844% | 97.844% | 97.956% | 97.844% |
| banknote | 95.472% | 95.472% | 92.131% | 95.599% |
| wine | 71.953% | 71.953% | 71.701% | 71.741% |

Flower FedAdam has slightly higher mean accuracy on WDBC under this configuration; it is lower on Banknote and red wine. Centralized training differs by dataset and requires raw-record pooling. Those observations are reported without claiming universal superiority or privacy equivalence. Cohortplane versus Flower FedAvg is a numerical tie, not a novel learning result.

Preprocessing uses feature-vector-group hashing for the held-out split, followed by training-only mean/std normalization shared across simulated sites and clipping to [-10,10]. This reduces exact-vector leakage but cannot detect unknown specimen/batch relationships. It is not privacy-preserving distributed preprocessing. WDBC uses 30 features, unlike the older two-feature demonstration. Wine uses only the red-wine file and a binary target. Full preparation is in `benchmarks/general.py`, reused directly by the comparison rather than copied into a different split pipeline. The comparator reads the actual site files produced for the Cohortplane run.

## Question 2: are our evidence decisions stronger than equivalent policies?

**No decision advantage was found when the same rules and metadata were supplied.** We compare:

- Cohortplane's actual decision engine, backed by real fixture evaluations and versioned records.
- A small explicit reference predicate over raw state, independently authored in the benchmark.
- MLflow 3.18.0 `validate_evaluation_results`, using our adapter to express state conditions and per-site thresholds as metrics.

The adapter reads raw definitions, node metadata and recorded measurements, and never reads Cohortplane's decision, reasons or stored `passed` flags. It includes freshness, revocation, version/context matching, enabled/online sites, per-site minimum records and per-site/pooled thresholds. The explicit policy checks the same inputs. MLflow's validator is executed, not mocked.

The fixture scenarios are valid evidence; replaced/revoked measurement; revoked cohort, scope or evidence; expired evidence; offline/disabled node; changed dataset; changed declared context; a failed site despite a passing pooled score; and refreshed evidence after expiry. Thirteen scenarios repeated three times give **39 cases per implementation**. Every implementation returns the expected decision: six allow cases and 33 block cases. The repetitions reuse the same synthetic semantics and are not 39 independent real-world studies. Expiry and offline states are deliberately injected into fixture state; this is not a wall-clock waiting or WAN outage test.

MLflow does not discover this metadata or enforce a live deployment merely by validating metrics. Our adapter supplies the metadata mapping; external serving integration would also be needed. Conversely, Cohortplane's metadata is operator-declared, not remotely attested. This comparison measures **decision-rule equivalence**, not complete serving-stack equivalence, integration labor, security, overhead or fault recovery. We do not score a default MLflow validator as failing rules it was never configured to check. We also do not claim it natively provides our custom adapter.

## What is actually ours, and what is still unproven?

The implemented Cohortplane contribution is the connection among node-local execution, immutable definitions, real validation jobs, evidence records, dependency explanations, project policy and per-request deployment resolution. Its usefulness is plausible and inspectable, but neither equivalent FedAvg nor equivalent boolean decisions proves superiority.

What remains to establish a competitive advantage is a matched complete-stack study: equal serving rules, identity, persistence, network, workload and failure injections; then compare false allows, time to detect an invalid dependency, recovery steps, operator task time and incremental serving latency. Human task-time comparisons require participants and controlled tasks. Full Flower/FLARE/OpenFL runtimes and an equivalently integrated MLflow stack have not been benchmarked here. They must not be represented as losing or unsupported based on these limited experiments.

Internal NumPy/scalar timings and read-snapshot tests remain useful engineering evidence, but have moved into a collapsed developer appendix on the website. Their attribution is “our measurement of our implementation,” not “our competitive advantage.”

## Reproduce

The comparison environment is isolated from production dependencies. Its exact installed package snapshot is `benchmarks/comparison-requirements.lock`.

```sh
uv venv .state/comparison-env --python 3.12
uv pip install --python .state/comparison-env/bin/python -r benchmarks/comparison-requirements.lock
uv pip install --python .state/comparison-env/bin/python --no-deps -e .
.state/comparison-env/bin/python benchmarks/method_comparison.py
.state/comparison-env/bin/python benchmarks/policy_comparison.py
uv run python scripts/publish_results.py
```

The scripts download pinned public archives if absent, use temporary state and remove generated credentials/data on exit. They overwrite `method-comparison.json` and `policy-comparison.json`; preserve historical snapshots if desired. Source hashes identify the exact runner and execution code. No paid model API or cloud GPU is required. The website summary is generated from the raw reports, not manually typed results.

## Primary method references

- [Flower strategy API](https://flower.ai/docs/framework/ref-api/flwr.server.strategy.FedAvg.html) and [FedAdam](https://flower.ai/docs/framework/ref-api/flwr.server.strategy.FedAdam.html). The benchmark executes the installed 1.45.0 compatibility strategy API; it does not run a ServerApp/SuperNode deployment.
- [MLflow model validation documentation](https://mlflow.org/docs/latest/model-evaluation/) and [validator source](https://mlflow.org/docs/latest/api_reference/_modules/mlflow/models/evaluation/validation.html). Metrics and thresholds are supplied by our adapter.
- [Raw paired method results](results/method-comparison.json), [raw policy results](results/policy-comparison.json), [prior engineering experiments](general-infrastructure.md).
