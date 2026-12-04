# Optimization plan and publication gate

December 4, 2026. Initially local-only; the user subsequently authorized releasing the verified optimization and architecture explanation. No competitive speed claim is supported by these results. Existing published comparisons remain historical measurements of their recorded source hashes.

## Product hypothesis

Cohortplane should reduce the work required to keep distributed model deployments usable only while their evidence remains applicable. The useful outcome is a correct decision after data, definitions, sites or permissions change, with bounded overhead and a traceable recovery path. Prediction accuracy is a training-engine concern; matching Flower FedAvg is expected, not a differentiator.

The next candidate differentiator is incremental revalidation: identify exactly which evidence depends on a changed resource, rerun only affected evaluations, and give the operator an actionable recovery plan. This is a proposed direction, not an implemented advantage. The current planner is a priority/cost heuristic, not an optimal or learned scheduler. External training engines should eventually be adapters behind the same workflow rather than reimplemented merely to chase accuracy.

## Implemented local optimization

`assess` previously decoded every evidence record in the project on each decision. It now selects the latest matching scope record using a partial SQLite expression index. Every request still checks current dependencies within its database snapshot. There is no decision cache, TTL approval window or fallback to an older unrevoked record. Existing stores acquire the index when opened; first creation scans existing records and can delay startup, so production migration time still needs measurement at realistic scale.

The index preserves evaluated-time and creation-time ordering, project isolation, updates and revocation. Dependencies and site checks still scale with the selected sites; this does not make the whole product constant-time or remove network round trips. A request concurrent with a write sees its existing snapshot; the next snapshot sees the committed change. This does not claim revocation can cancel an already-running prediction.

### Local measurements

Same authenticated decision route, same database and fixture metadata, alternating old/new execution order. Five warmups followed by 30 measured requests per method and size. The old method is the actual previous full-scan selection. Both methods run against the indexed database for the read experiment. Two synthetic sites; half of historical records belong to unrelated scopes. TestClient exercises the application in process, not a network server.

| Historical evidence records | Previous median | Indexed median | Previous p95 | Indexed p95 |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 2.715 ms | 2.122 ms | 2.928 ms | 2.304 ms |
| 1,000 | 7.712 ms | 2.230 ms | 8.475 ms | 2.327 ms |
| 10,000 | 92.015 ms | 2.617 ms | 105.181 ms | 2.861 ms |

At 10,000 records the median is about 35.2× faster than our old scan. This is an internal improvement, not a competitive result, WAN latency or sustained-load result. These small sequential samples provide descriptive p95 values, not a tail-latency guarantee.

Separate fresh-database write trials insert 10,000 synthetic records in one transaction, three trials per method, alternating order. Median batch time rises from 57.633 ms without the index to 71.240 ms with it (23.6% slower); database size rises from 5,005,312 to 5,365,760 bytes (7.2%). That workload excludes per-write audit and single-record commit costs. The read improvement trades write cost and disk space for bounded record selection.

Validation: 28 tests passed, including existing-database backfill, cross-project/scope isolation, snapshot visibility, latest-revoked behavior and index maintenance after changes. The 39-scenario explicit-policy/MLflow comparison also passed against the optimized implementation. No prior report was overwritten. The raw measurements and code hashes are in [local lookup results](local-results/evidence-lookup.json) and [local policy results](local-results/optimized-policy.json).

Reproduce with `uv run --extra dev --extra accelerated python benchmarks/evidence_lookup.py`. Output remains under `.state/`; the script does not publish website assets. The local report is a retained snapshot, not automatically regenerated.

## Next experiments, fixed before execution

1. **Complete serving stack.** Compare Cohortplane with MLflow plus a documented policy integration and an OPA-backed alternative. Each gets the same raw metadata, indexes, identity, persistence and fail-closed rules. Use actual HTTP processes, the same model, network topology, machines and client loads. Separate setup cost, policy-decision latency and full prediction latency. Pin versions and give each implementation a documented optimization budget. A competitor that fails the semantics must be fixed before scoring its speed; missing functionality is not a timed failure.
2. **Invalidation and recovery.** Mutate evidence, definitions, site state and data versions under concurrent reads. Measure incorrect allows/blocks, time from committed change to rejection, requests already in flight, restart behavior and restoration work. Inject partitions and controller restarts with the same timing for every stack. Do not hide reduced consistency behind faster caching.
3. **Selective revalidation.** First implement explicit dependency tracking and verify its affected set against a full recomputation oracle. Compare it with a competent dependency-aware baseline as well as full reevaluation. Measure evaluations actually avoided, wrong reuse, wall time, model compute and write amplification across sparse and widespread changes. Shared dependencies, expiry and simultaneous mutations must be included. Existing MLflow lineage and OPA indexing mean that dependency tracking/indexing alone is not a novel claim.
4. **Operator value.** Publish reproducible setup and recovery tasks first. Automated command counts are descriptive, not human time saved. Claims about integration effort require a controlled participant study; developer familiarity must be balanced.

## Prospective release criteria

These criteria are set after the initial internal pilot and apply to future external studies, not retroactively to the table above:

- Predeclare scenarios, sizes, baseline configurations, tuning budgets and primary metrics. Retain all valid runs, including losses. Correctness gates precede speed ranking.
- Require zero observed incorrect allows in the predefined mutation/failure matrix; this is a test outcome, not a universal safety proof.
- For a performance claim, require at least a 20% median improvement in the declared primary workload across five independent process runs, paired uncertainty reporting, and no unexplained correctness or p95 regression. Publish scope, absolute values, write/storage costs and adverse workloads alongside the claim.
- If only sparse-change workloads improve, describe that bounded advantage; do not claim overall superiority. Equal or better results from a properly tuned competing stack must remain visible.
- Keep new results and UI claims local until the relevant gate passes. Failure to find a competitive benefit means revise the architecture or positioning, not select a weaker comparator.

## Primary references inspected

[MLflow Model Registry](https://www.mlflow.org/docs/latest/registry/) documents lineage and versioning; these are established capabilities, not uniquely ours. [MLflow serving](https://mlflow.org/docs/latest/ml/deployment/) describes deployment facilities. [OPA policy performance](https://www.openpolicyagent.org/docs/policy-performance) documents indexing and policy optimization; a fair policy baseline should use them. These references inform the proposed study and do not substitute for a measured implementation comparison.
