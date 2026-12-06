# Check the serving node's current data snapshot

For evidence-scoped deployments, the controller now returns the dataset ID and this node's version from the accepted evidence record. Before prediction, the node checks its local feature/measurement/cohort bindings and reads the bounded CSV against that content hash. Changed bytes, a missing file or changed local context fail closed with HTTP 503, even before the next heartbeat. An older controller that omits the binding also fails closed for scoped inference. Upgrade controller and nodes together.

This adds a full bounded dataset read/parse to each scoped prediction: at most 16 MiB and 10,000 records under the existing contract. It is not a free latency optimization; no freshness cache is used. The comparison is a point-in-time snapshot, not a lock against later filesystem changes. Unmanaged endpoints remain unmanaged unless the project requires evidence.

[Real-model results](../benchmarks/local-freshness/results.json) repeat the six WDBC/Banknote forests and additionally test mutations without heartbeats. The controller can still report eligible while local inference refuses changed local bytes. Restoring the evaluated bytes permits prediction again. A change on another node remains undetected until that node reports: this negative control is retained in the results. Request timing arrays include the in-process HTTP/control/evidence/model path; they are not isolated hashing timings or WAN benchmarks.

This closes the local stale-data window in the managed endpoint. It does not establish node honesty, prevent an administrator from calling a model directly, check physical measurement truth, or supply HA. The controller remains a single SQLite service. Supported models are bounded logistic classifiers and administrator-provisioned fixed-shape ONNX binary classifiers; ONNX training is not supported.

The previous [lifecycle audit](../benchmarks/evidence-lifecycle/) is historical evidence for the version tested there. Its pre-heartbeat acceptance result no longer describes current local-node serving; raw old results remain unchanged.

## External collaboration comparison — not yet run

Use an authorized multi-site research task with actual independent operators. Compare this workflow with equivalent MLflow validation plus an OPA/application gate. Fix model, data/version rules, expiry, revocation and outage scenarios in advance. Measure false accepts/refusals, recovery time, operator effort and data disclosure, including controller outages and unreported remote changes. No independent deployment, malicious-node or HA advantage is currently demonstrated.

Optional [cross-node confirmations](cross-node-freshness.md) now cover unreported remote changes before a bounded-age confirmation. Scopes without the option keep the behavior measured above.
