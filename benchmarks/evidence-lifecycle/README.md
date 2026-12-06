# Evidence invalidation at prediction time

[Protocol, complete results, limitations and reproduction](../../docs/positioning-experiment.md).

12/12 reported invalidation cases blocked governed predictions. All three unchanged controls remained available. Six revalidations restored serving. All three unreported data changes remained allowed until the node heartbeat reported the new version; each then blocked.

Synthetic datasets and independent node objects with in-process HTTP transport. No remote-network latency, external-site validation, secure aggregation or arbitrary-model claim. Unreported data drift is deliberately retained as a blind spot.

Historical behavior: these raw results predate the [local freshness check](../../docs/local-freshness.md). Current serving rejects unreported changes on the serving node; other-node drift still requires reporting. Reproduce the historical result at commit `b7d38f64f8a6e36f92de062f8d3da2a9e278e9b9`.
