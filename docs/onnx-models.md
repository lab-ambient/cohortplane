# Administrator-provisioned ONNX binary classifiers

Evaluation and node-local serving now accept `onnx-binary-v1` alongside the existing logistic model. The controller registers a hash and tensor contract; a node administrator provisions the corresponding file locally. Nodes never download model URLs or execute uploaded Python. This is an opt-in trusted runtime, **not a sandbox for hostile models**.

Install the optional runtime on participating nodes:

```sh
uv sync --extra onnx
```

Add a map to each node's private configuration (replace the placeholder with the file's actual SHA-256):

```json
{"model_artifacts":{"ACTUAL_64_CHARACTER_SHA256":"/srv/models/forest.onnx"}}
```

Register the model through the console's specification field, SDK or API:

```json
{
  "name":"Reviewed binary forest",
  "spec":{
    "kind":"onnx-binary-v1",
    "features":["feature_a","feature_b"],
    "artifact_sha256":"ACTUAL_64_CHARACTER_SHA256",
    "input_name":"features",
    "output_name":"probabilities",
    "positive_class_index":1,
    "threshold":0.5
  }
}
```

One float32 input of fixed shape `[1, feature_count]`, one designated float32 probability output `[1,2]`, and unique ordered features (1–32). Other outputs such as labels may exist. The administrator must verify that the selected probability column denotes label 1 and that preprocessing and feature units match the dataset. Rows keep the existing finite numeric range `[-10,10]` and binary labels. Probabilities must be finite, within `[0,1]`, and sum to one within tolerance. Use zipmap-disabled ONNX exports; a dictionary output is not supported.

Files are limited to 64 MiB and 4,096 nodes. External initializers, custom domains, local functions and control-flow subgraphs are rejected. Standard ONNX and `ai.onnx.ml` operators are allowed. These restrictions reduce accidental incompatibility; they do not make native execution safe for malicious artifacts. Review files before provisioning. The runtime uses verified bytes, CPU and one thread, and retains at most eight sessions. It rereads and hashes the artifact for each evaluation/prediction, so changed files fail closed even with a cached session; this has I/O overhead.

Existing signed jobs, local dataset policy, aggregate metrics, evidence gates, model immutability and revocation paths apply. **ONNX federated training is not implemented** and is rejected before scheduling. The default logistic runtime needs no ONNX installation. Secure aggregation, differential privacy, remote attestation and multi-controller HA remain out of scope.

## Real trained models and fair controls

Six scikit-learn random forests: UCI WDBC and Banknote, seeds 7/19/43, 64 trees, maximum depth 6. Stratified 70/30 record splits, training-only MinMax preprocessing, no test-driven tuning. Each test set was partitioned among three node instances using production controller/node APIs and an in-process HTTP transport. The same model and exact ONNX graph were used for every inference arm.

- **1,749 test-record evaluations** across six runs (records repeat across split seeds; not 1,749 unique people).
- Cohortplane probabilities matched direct ORT **exactly**, with the same predictions and metrics. Maximum sklearn-to-ONNX probability difference was **1.58e-7**.
- WDBC test accuracy **92.40–96.49%**; Banknote **98.54–99.03%**. These accuracies belong to the fitted forest and data split, **not a new Cohortplane algorithm**.
- All six missing-evidence deployment attempts returned 409. Eligible serving returned 200. Changed artifact bytes and revoked evidence each blocked all six subsequent serving attempts with 503. All six unconfigured artifacts were refused.
- The production path also reads/hashes data, validates contracts and exchanges evidence through HTTP routes. Direct ORT compute timing is a lower bound with less work, not a competing end-to-end runtime benchmark. Both raw timing observations are published without presenting a speed win.

The gate's accuracy threshold of 0.5 is a deliberately modest predeclared research acceptance rule; it is not a medical acceptance standard. Independent node operators and their reported dataset versions remain trusted. These local simulated partitions do not establish distributed-network throughput or external deployment readiness.

[Protocol, complete outcomes, execution notes and runner](../benchmarks/onnx-evaluation). [WDBC](https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic) and [Banknote](https://archive.ics.uci.edu/dataset/267/banknote+authentication) are third-party UCI datasets under CC BY 4.0; credit their listed creators. Exact archive and graph hashes are retained. No trained weights or raw datasets are committed.

## Reproduce

```sh
uv sync --extra dev --extra onnx
uv run --extra dev --extra onnx --with scikit-learn==1.9.1 --with skl2onnx==1.20.0 python benchmarks/onnx-evaluation/run.py
```

The pinned model libraries reflect this recorded environment; full dependency versions are in `results.json` and `environment.txt`. The runner verifies public source archives, trains fresh models with the frozen seeds, and uses temporary databases. It refuses to replace an existing results file. No paid API or GPU was used.
