# Diagnosing a missing confirming node

The freshness status endpoint now identifies which required nodes are waiting, confirmed, mismatched or expired, with reply age. `InferenceClient.predict_fresh` raises `FreshnessError` carrying this state when confirmation fails or its client wait expires. It never converts that failure into an unchecked prediction. The last observed node state is retained at the deadline. Client wait expiry raises `FreshnessTimeoutError`, also a `TimeoutError`, so existing timeout handlers remain compatible. Transport errors remain HTTP-client exceptions.

```python
from cohortplane.sdk import FreshnessError

try:
    prediction = client.predict_fresh(
        deployment, features, measurement_id, cohort_id, timeout=10
    )
except FreshnessError as error:
    print(error.state["status"], error.state.get("nodes", []))
    # Inspect the named node's process, connectivity and dataset binding.
    # After repair, request a NEW confirmation; do not reuse a consumed proof.
```

The public WDBC reproduction uses an actual controller, two node processes and inference service over loopback HTTP. It kills the remote node while its last heartbeat still makes the scope eligible, identifies that node during a three-second SDK wait, then restarts its persisted configuration and obtains a new proof. Manual HTTP orchestration uses the same checks. Normal and recovered prediction outputs match; this is operational diagnosability, not higher inference accuracy or stronger checks than an equivalent implementation.

Run `PYTHONPATH=src .venv/bin/python benchmarks/freshness-recovery/run.py`. The script manages only its dedicated `.state/freshness-recovery-v1` processes. Results preserve all scenarios. Four earlier harness failures are retained in `attempt-*.json`: wrong list endpoint, wrong workspace key, starting evaluation before node heartbeats, and an invalid uppercase deployment slug. The corrected harness waits for actual heartbeats and uses the documented contracts; it does not weaken freshness checks.

This is not a WAN deployment, independent operator trial, controller high availability or a hard real-time timeout guarantee. Nodes remain trusted; data can change after confirmation. Human diagnosis/recovery effort remains unmeasured.
