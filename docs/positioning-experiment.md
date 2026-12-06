# Evidence invalidation at prediction time

## Question and scope

Do governed predictions react to evidence revocation, changed data and definition replacement, and where is the reporting boundary?

**Engineering experiment with synthetic inputs.** Synthetic datasets and independent node objects with in-process HTTP transport. No remote-network latency, external-site validation, secure aggregation or arbitrary-model claim. Unreported data drift is deliberately retained as a blind spot.

## Recorded result

12/12 reported invalidation cases blocked governed predictions. All three unchanged controls remained available. Six revalidations restored serving. All three unreported data changes remained allowed until the node heartbeat reported the new version; each then blocked.

Six intervention types × three seeds, each with two node objects and fresh storage. Inference used the real serving API over in-process HTTP transport. The unchanged static-approval control would continue to allow every initially approved request; it is an intentionally missing invalidation layer, not a competing product. Revoked evidence and reported data changes were revalidated; measurement and cohort revocations were not counted as automatically recoverable. No controller expiry, outage or remote network experiment is claimed here.

| Seed | Intervention | Initial HTTP | After intervention | After reporting | After revalidation |
|---|---|---|---|---|---|
| 7 | control_unchanged | 200 | 200 | — | — |
| 7 | evidence_revoked | 200 | 503 | — | 200 |
| 7 | measurement_superseded | 200 | 503 | — | — |
| 7 | cohort_revoked | 200 | 503 | — | — |
| 7 | data_changed_reported | 200 | 503 | — | 200 |
| 7 | data_changed_unreported | 200 | 200 | 503 | — |
| 19 | control_unchanged | 200 | 200 | — | — |
| 19 | evidence_revoked | 200 | 503 | — | 200 |
| 19 | measurement_superseded | 200 | 503 | — | — |
| 19 | cohort_revoked | 200 | 503 | — | — |
| 19 | data_changed_reported | 200 | 503 | — | 200 |
| 19 | data_changed_unreported | 200 | 200 | 503 | — |
| 43 | control_unchanged | 200 | 200 | — | — |
| 43 | evidence_revoked | 200 | 503 | — | 200 |
| 43 | measurement_superseded | 200 | 503 | — | — |
| 43 | cohort_revoked | 200 | 503 | — | — |
| 43 | data_changed_reported | 200 | 503 | — | 200 |
| 43 | data_changed_unreported | 200 | 200 | 503 | — |

## Protocol and provenance

The protocol was committed locally before the first execution. This is an internally frozen protocol, not an external preregistration or independent replication. Results were recorded on macOS-27.2.1-arm64-arm-64bit. The final run used source commit `f35041527540ef8685f9e3cb1779603afc5d1588` and protocol SHA-256 `e2510147d28f4af2385901d20bdfdb84580d3a3e0e4ce46e762f2895501e1ae8`.

The committed report includes every declared case and failure. The first completed run is retained as `prior-results.json`; the final run follows runner formatting and recording hardening. Neither run is selected for better metrics. Where a preflight setup failed, `PILOT.md` and `pilot-results.json` retain the failure and explain the correction. Production implementation and acceptance thresholds were not changed to obtain these results.

- [Frozen protocol](../benchmarks/evidence-lifecycle/protocol.json)
- [Complete final records](../benchmarks/evidence-lifecycle/results.json)
- [First completed records](../benchmarks/evidence-lifecycle/prior-results.json)
- [Executable experiment](../benchmarks/evidence-lifecycle/run.py)

## Reproduce

Run from the repository root. Use a fresh output directory; the script refuses to overwrite an earlier run. Dependencies and native prerequisites are documented in the project README. No private data or paid service is required.

```sh
uv sync --extra dev
uv run python benchmarks/evidence-lifecycle/run.py --out .state/evidence-lifecycle-new
```

## Interpretation

These observations support the implemented workflow within the stated cases. They do not measure external user adoption, integration time saved, production reliability or overall superiority. Existing public-data studies and their negative outcomes remain separate evidence; this experiment does not replace or relabel them.
