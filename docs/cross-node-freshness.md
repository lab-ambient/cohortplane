# One-use cross-node freshness confirmations

A scope can now require `freshness_max_age_seconds` (integer 1–30). Before a scoped prediction, the serving node requests a confirmation from **every node represented in the accepted evidence**, including nodes not currently serving the model. Each node reads its bounded local dataset and checks its evaluated content hash plus feature, measurement and cohort bindings. The controller binds confirmations to requester, deployment and evidence, and atomically consumes them once.

This closes a specific old failure mode: a changed remote dataset could remain usable until its heartbeat. Missing, mismatched, nonresponsive or expired confirmations fail closed. A scope without this optional requirement retains the old heartbeat-based remote behavior. Upgrade controller and nodes together.

```python
from cohortplane.sdk import InferenceClient

# Register a scope with freshness_max_age_seconds=5 using the controller SDK.
# Evaluation and deployment creation remain the existing scoped workflow.
client = InferenceClient(node_url, node_inference_token)
try:
    result = client.predict_fresh(deployment_id, features, measurement_id, cohort_id)
finally:
    client.close()
```

Use the node's separate inference credential. Node workers must keep polling; this handshake adds full bounded dataset reads and a network/availability dependency. The helper requests, polls and submits the one-use ID. Its wait timeout is not a strict overall network deadline (individual HTTP calls have their own timeout). A prediction failure can consume the ID; request a new confirmation instead of replaying it.

HTTP integrations: `POST /freshness/{deployment}`, poll `GET /freshness/{deployment}/{id}`, then `POST /predict/{deployment}` with `freshness_id` plus the normal prediction fields. The controller's authorization is POST-only when consuming confirmations; GET resolution never consumes one. New checks expire at the scope age limit measured from request creation (default 5 seconds). Dataset reads, network delays and final consumption share this budget. Slow peers can now cause earlier expiry. Previously issued checks keep their stored deadline. The study below predates this change. At most 32 pending/ready checks per project are allowed. Old check objects are pruned after an hour when starting new checks; audit events remain under the existing retention model.

## Matched real-model experiment

Six trained random forests on public WDBC and Banknote data, seeds 7/19/43, across three in-process nodes. Same evaluated graphs and records as the ONNX study. Every scenario uses the unchanged heartbeat metadata and compares the old path, the new path, and an independent equivalent on-demand hash/expiry predicate. This is not a live OPA benchmark.

- 6 unchanged-data controls succeeded.
- All 24 remote-change, missing-file, no-response and expired-confirmation cases were refused; the heartbeat-only path accepted them.
- All 12 attempted reuses of accepted confirmations were refused.
- **All 6 remote changes after confirmation remained allowed within the freshness window.** This negative control is retained.
- The independent equivalent predicate agreed in all 36 scenarios. There is no claim of an advantage over a correctly configured policy integration.

[Protocol, executable study and full results](../benchmarks/cross-node-freshness/). Reported latency includes in-process HTTP, hashing and inference; it is not WAN or production-load evidence. A no-response case is tested by withholding a reply and attempting prediction while pending, not by waiting through a real network outage.

This is bounded-age snapshot evidence, not simultaneous distributed locking or remote attestation. Nodes remain trusted; their claims can be false. Data can change after the check, the controller is still a single SQLite service, and more required nodes reduce availability. The scope does not establish clinical measurement truth, HA, privacy guarantees or cross-organization adoption. ONNX support remains bounded binary classification, with no ONNX training.

The [previous local-freshness study](local-freshness.md) remains accurate for scopes without this new option. Its historical remote-drift acceptance results are preserved unchanged.
