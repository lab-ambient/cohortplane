# Serving-node freshness before heartbeat

Run `.venv/bin/python benchmarks/local-freshness/run.py` with the environment/cache from [ONNX evaluation](../onnx-evaluation/README.md). It repeats that trained 64-tree, depth-6 forest protocol on WDBC and Banknote, seeds 7/19/43, identical splits and direct ORT/sklearn controls. No model quality thresholds were tuned for this change.

After each eligible deployment, read 21 end-to-end in-process prediction timings; mutate the local CSV bytes without a heartbeat, check controller eligibility and prediction refusal, restore bytes, and repeat the mutation on another node as a negative control. All six local mutations returned 503 while the controller remained eligible; restoring bytes returned 200. All six unreported other-node mutations remained 200. This explicitly demonstrates the remaining remote-reporting gap. Existing changed-model and revoked-evidence checks also remain in the result.

CSV files here were only 13–35 KB. Median complete request times were 3.71–4.37 ms on this machine, including HTTP test transport, controller queries, dataset validation and model inference. No isolated overhead, maximum-size throughput, real WAN or HA conclusion follows. See [boundaries](../../docs/local-freshness.md).
