import csv
import hashlib
import io
import math
from pathlib import Path

from cohortplane.contracts import parse_model


class NodeRefusal(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def load_dataset(path, features, expected=None):
    file = Path(path)
    if file.stat().st_size > 16 * 1024 * 1024:
        raise NodeRefusal("invalid_dataset")
    with file.open("rb") as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024:
        raise NodeRefusal("invalid_dataset")
    version = hashlib.sha256(raw).hexdigest()
    if expected and version != expected:
        raise NodeRefusal("dataset_changed")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
        if reader.fieldnames not in (
            ["record_id", "split", *features, "label"],
            ["subject_id", "split", *features, "label"],
        ):
            raise ValueError("schema")
        data = {"train": [], "test": []}
        subjects = {}
        for row in reader:
            sid, split = row[reader.fieldnames[0]], row["split"]
            if not sid or len(sid) > 128 or split not in data:
                raise ValueError("subject or split")
            if sid in subjects and subjects[sid] != split:
                raise ValueError("subject leakage")
            subjects[sid] = split
            x = [float(row[f]) for f in features]
            y = int(row["label"])
            if y not in (0, 1) or any(not math.isfinite(v) or abs(v) > 10 for v in x):
                raise ValueError("invalid numerical input")
            data[split].append((sid, x, y))
            if sum(map(len, data.values())) > 10000:
                raise ValueError("dataset limit")
    except (ValueError, KeyError, UnicodeError, TypeError, csv.Error) as exc:
        raise NodeRefusal("invalid_dataset") from exc
    return data, version


def probability(model, features):
    z = model["intercept"] + sum(w * x for w, x in zip(model["weights"], features, strict=True))
    if z >= 0:
        return 1 / (1 + math.exp(-z))
    e = math.exp(z)
    return e / (1 + e)


def execute(task, dataset, policy, onnx_runtime=None):
    kind = task["operation"]
    if kind not in policy.get("kernels", ["evaluate"]):
        raise NodeRefusal("policy_denied")
    if kind == "train" and not policy.get("allow_weight_export", False):
        raise NodeRefusal("policy_denied")
    context = task.get("evidence_context")
    if context and any(dataset.get(k) != context[k] for k in ["measurement_id", "cohort_id"]):
        raise NodeRefusal("policy_denied")
    model = parse_model(task["model"]).model_dump()

    def predict(x):
        return probability(model, x)

    if model["kind"] == "onnx-binary-v1":
        if kind != "evaluate" or onnx_runtime is None:
            raise NodeRefusal("policy_denied")
        predict = onnx_runtime.prepare(model)
    if dataset["features"] != model["features"]:
        raise NodeRefusal("invalid_dataset")
    data, version = load_dataset(dataset["path"], model["features"], task["dataset_version"])
    rows = data["train" if kind == "train" else "test"]
    n = len(rows)
    subjects = len({r[0] for r in rows})
    minimum = max(5, policy.get("min_subjects", 10), task["min_subjects"])
    if subjects < minimum or n > policy.get("max_records", 10000):
        raise NodeRefusal("policy_denied")
    base = {"n": n, "subjects": subjects, "dataset_version": version}
    if kind == "evaluate":
        result = {**base, "tp": 0, "tn": 0, "fp": 0, "fn": 0, "brier_sum": 0.0, "loss_sum": 0.0}
        for _, x, y in rows:
            p = predict(x)
            predicted = int(p >= model["threshold"])
            result[{(1, 1): "tp", (0, 0): "tn", (1, 0): "fp", (0, 1): "fn"}[(predicted, y)]] += 1
            result["brier_sum"] += (p - y) ** 2
            clipped = max(1e-12, min(1 - 1e-12, p))
            result["loss_sum"] -= y * math.log(clipped) + (1 - y) * math.log(1 - clipped)
        return result
    if kind != "train" or task["epochs"] * n * len(model["weights"]) > 2_000_000:
        raise NodeRefusal("policy_denied")
    backend = dataset.get("compute_backend", "scalar")
    if backend not in {"scalar", "numpy"}:
        raise NodeRefusal("policy_denied")
    if backend == "numpy":
        from cohortplane.node.vector import train

        return {**base, **train(model, rows, task["epochs"], task["learning_rate"])}
    for _ in range(task["epochs"]):
        grad = [0.0] * len(model["weights"])
        bias = 0.0
        for _, x, y in rows:
            error = probability(model, x) - y
            bias += error
            for i, value in enumerate(x):
                grad[i] += error * value
        rate = task["learning_rate"] / n
        model["weights"] = [max(-20, min(20, w - rate * g)) for w, g in zip(model["weights"], grad)]
        model["intercept"] = max(-20, min(20, model["intercept"] - rate * bias))
    return {**base, "weights": model["weights"], "intercept": model["intercept"]}
