# Evidence invalidation at prediction time

[Protocol, complete results, limitations and reproduction](../../docs/positioning-experiment.md).

12/12 reported invalidation cases blocked governed predictions. All three unchanged controls remained available. Six revalidations restored serving. All three unreported data changes remained allowed until the node heartbeat reported the new version; each then blocked.

Synthetic datasets and independent node objects with in-process HTTP transport. No remote-network latency, external-site validation, secure aggregation or arbitrary-model claim. Unreported data drift is deliberately retained as a blind spot.
