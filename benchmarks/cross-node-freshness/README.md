# Cross-node confirmation study

[API, results and limits](../../docs/cross-node-freshness.md). `protocol.json` was written locally before execution. The first harness attempt failed scope validation because it passed output-only fields; the corrected runner filters the input contract. No completed model outcome was removed or used to retune the implementation.

Prepare public WDBC/Banknote inputs as in [ONNX evaluation](../onnx-evaluation/), install the same locked model dependencies, then run from the repository root:

```sh
uv run python benchmarks/cross-node-freshness/run.py
```

The runner trains the same six forests and retains all 36 freshness cases in `results.json`, along with graph/split hashes, predictive metrics and the original artifact/evidence controls. Preserve the published results before a replication. Faults are injected around real model execution; no-response and expiry use withheld replies/controlled time, not a physical WAN outage. The comparator is an independently implemented equivalent predicate, not an installed OPA service.
