# Running an independent data node

An administrator enrolls the node through the console or `POST /api/projects/{project}/nodes`. Enrollment returns a node credential and the control-plane signing public key once. Transfer these through an authenticated operator channel. Node operators write their own configuration; the controller never selects a local path.

```json
{
  "gateway": "https://control.example.org",
  "project": "project_FROM_ENROLLMENT",
  "node_id": "node_FROM_ENROLLMENT",
  "token": "CREDENTIAL_FROM_ENROLLMENT",
  "public_key": "PINNED_PUBLIC_KEY_FROM_ENROLLMENT",
  "journal": "/private/cohortplane/journal.db",
  "datasets": [{
    "id": "health-cohort",
    "path": "/private/datasets/cohort.csv",
    "features": ["radius", "texture"],
    "synthetic": false,
    "provenance": "Describe the authorized source and study context; omit patient identifiers."
  }],
  "policy": {
    "kernels": ["evaluate"],
    "min_subjects": 20,
    "max_records": 10000,
    "allow_weight_export": false,
    "allow_serving": false
  }
}
```

Store this file with restrictive permissions and run `cohortplane node --config /private/node.json`. No inbound node port is needed for evaluation/training. HTTPS is required unless explicit development mode is set for loopback or the local Compose hostname.

## Dataset contract

CSV columns must exactly match `subject_id,split,<ordered feature names>,label`. `split` is `train` or `test`; a subject may not appear in both. Labels are binary 0/1. Features are finite numbers between -10 and 10. The current trusted runtime accepts at most 32 features, 10,000 records and 16 MiB per dataset. Operators must choose and document a feature transform that is identical across sites. No automatic normalization is fitted on held-out data.

Dataset IDs and provenance are shared metadata. Keep identifiers, dates and sensitive information out of them. Dataset hashes are also metadata and may reveal equality with known datasets. Dataset contents remain local. The initial protocol checks subject separation within each node; it cannot detect the same person represented by different identifiers across sites. Cross-site identity deduplication remains the operators' responsibility.

Dataset changes invalidate previously pinned jobs. Resubmit a new run after reviewing the new dataset version. Existing results remain linked to their original digest. Minimum cohort thresholds count distinct subjects; metric weighting uses records and may give repeated records greater influence.

## Training and inference

To permit training, add `train` to `kernels` and set `allow_weight_export: true`. Training exports weights, intercept and training counts. Review this disclosure explicitly. Per job, epochs are 1–20 and feature-row-epoch work is capped at 2,000,000. A run has at most 10 rounds and 32 nodes.

For inference, set `allow_serving: true`, generate a separate private token of at least 32 characters, and run:

```sh
cohortplane inference --config /private/node.json --token-file /private/inference.token
```

Call `POST http://127.0.0.1:8790/predict/{deployment_id}` with that inference bearer token and `{"features":{"radius":0.5,"texture":0.2}}`. The complete feature set must match the model. The response includes probability, thresholded prediction, model ID and digest. This is a model output, not a diagnosis. The node must be listed in the active deployment and be able to reach the controller.

## Measurement bindings

Dataset entries may declare `measurement_id` and `cohort_id`. Scoped evaluation requires exact agreement with those local bindings and the advertised dataset identity. Update node configuration and restart/reannounce after registering replacement definitions. See [the evidence lifecycle](evidence.md).

## Domain-neutral records and optional acceleration

The header may be `record_id,split,<features>,label` or the legacy `subject_id,split,<features>,label`. IDs identify independent entities such as devices, documents or specimens. Repeated observations of the same entity must share an ID; IDs must not cross training and test splits. Wire fields `subjects` and `min_subjects` retain their names for compatibility and count distinct entities, not necessarily people. Neither format verifies the operator's real-world identity mapping.

Install `uv sync --extra accelerated` and set `"compute_backend": "numpy"` within a node's dataset configuration to opt into vectorized training. The default is `scalar`; an explicitly selected but missing NumPy installation fails the task rather than silently changing backend. Evaluation and serving retain scalar calculations. No GPU or paid API is used. Keep the backend stable while retrying a journaled job; floating-point reduction order can change exact digests despite numerical equivalence. The existing container image defaults to scalar and must install `.[accelerated]` if NumPy is selected.

Measurement wire fields `device` and `firmware` mean data source and source/transform version for non-device datasets; the UI uses those generic labels. No medical ontology or HealthKit dependency is required.
