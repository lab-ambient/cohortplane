"""Build the website's aggregate-only experiment data from committed raw reports."""

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/research/results"


def main():
    data = json.loads((RESULTS / "general-runtime.json").read_text())
    before = sum(
        [
            json.loads((RESULTS / f"http-before{suffix}.json").read_text())["results"]
            for suffix in ["", "-reversed"]
        ],
        [],
    )
    after = sum(
        [
            json.loads((RESULTS / f"http-after{suffix}.json").read_text())["results"]
            for suffix in ["", "-reversed"]
        ],
        [],
    )
    output = {
        "hardware": data.get("hardware", "Hardware not recorded; inspect raw report"),
        "scope": "Single-machine experiments; simulated sites",
        "kernel": data["kernel"],
        "domains": {},
        "http": [],
        "scale": [],
        "governed_cases": len(data["domains"]) + len(data["scale"]),
    }
    names = {
        "wdbc": "Health · WDBC",
        "banknote": "Document authentication · Banknote",
        "wine": "Product quality · Red wine",
    }
    for name, label in names.items():
        cases = [x for x in data["domains"] if x["dataset"] == name]
        output["domains"][name] = {
            "label": label,
            "cases": len(cases),
            "features": cases[0]["features"],
            "rows": cases[0]["train_records"] + cases[0]["test_records"],
            "partitions": [],
        }
        for partition in ["iid", "label_skew"]:
            subset = [x for x in cases if x["partition"] == partition]
            scores = [x["metrics"]["accuracy"] for x in subset]
            output["domains"][name]["partitions"].append(
                {
                    "name": partition,
                    "mean_accuracy": statistics.mean(scores),
                    "min_accuracy": min(scores),
                    "max_accuracy": max(scores),
                    "majority_accuracy": statistics.mean(x["majority_baseline_accuracy"] for x in subset),
                    "mean_log_loss": statistics.mean(x["metrics"]["log_loss"] for x in subset),
                }
            )
    for concurrency in [1, 8, 32]:
        output["http"].append(
            {
                "clients": concurrency,
                **{
                    name: {
                        "requests_per_second": statistics.median(
                            x["requests_per_second"] for x in rows if x["clients"] == concurrency
                        ),
                        "read_p95_ms": statistics.median(
                            x["read"]["p95_ms"] for x in rows if x["clients"] == concurrency
                        ),
                    }
                    for name, rows in [("before", before), ("after", after)]
                },
            }
        )
    output["http_requests"] = sum(x["requests"] for x in before + after)
    output["http_errors"] = sum(len(x["failures"]) for x in before + after)
    output["writer_isolation"] = {
        name: statistics.median(
            sum(
                [
                    json.loads((RESULTS / f"http-{name}{suffix}.json").read_text())[
                        "read_during_250ms_writer"
                    ]["samples_ms"]
                    for suffix in ["", "-reversed"]
                ],
                [],
            )
        )
        for name in ["before", "after"]
    }
    for nodes in [8, 16, 32]:
        rows = [x for x in data["scale"] if x["nodes"] == nodes]
        output["scale"].append(
            {
                "nodes": nodes,
                "median_ms": statistics.median(x["training_to_revocation_ms"] for x in rows),
                "jobs_per_case": rows[0]["jobs"],
            }
        )
    regression = json.loads((RESULTS / "general-regression.json").read_text())
    output["recovery_trials"] = len(regression["recovery"])
    output["algorithm_cases"] = len(regression["algorithm"]["cases"])
    methods = json.loads((RESULTS / "method-comparison.json").read_text())
    output["method_comparison"] = {
        "flower_version": methods["flower_version"],
        "cases": len(methods["cases"]),
        "datasets": {},
    }
    for dataset in output["domains"]:
        cases = [row for row in methods["cases"] if row["dataset"] == dataset]
        output["method_comparison"]["datasets"][dataset] = []
        for method in cases[0]["methods"]:
            output["method_comparison"]["datasets"][dataset].append(
                {
                    "method": method,
                    "accuracy": statistics.mean(row["methods"][method]["accuracy"] for row in cases),
                    "min_accuracy": min(row["methods"][method]["accuracy"] for row in cases),
                    "max_accuracy": max(row["methods"][method]["accuracy"] for row in cases),
                    "log_loss": statistics.mean(row["methods"][method]["log_loss"] for row in cases),
                    "brier": statistics.mean(row["methods"][method]["brier"] for row in cases),
                }
            )
    policy = json.loads((RESULTS / "policy-comparison.json").read_text())
    output["policy_comparison"] = {
        "cases": len(policy["cases"]),
        "mlflow_version": policy["mlflow_version"],
        "events": [row for row in policy["cases"] if row["trial"] == 0],
    }
    path = ROOT / "website/assets/experiments.json"
    path.write_text(json.dumps(output, indent=2) + "\n")
    print(path)


if __name__ == "__main__":
    main()
