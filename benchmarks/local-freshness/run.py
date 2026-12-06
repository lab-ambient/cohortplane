"""Repeat the real forest study, additionally test pre-heartbeat local drift."""

import importlib.util
import json
import platform
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("forests", HERE.parent / "onnx-evaluation/run.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
result = {
    "platform": platform.platform(),
    "scope": "Point-in-time local freshness; other nodes still require reporting",
    "runs": [],
}
for dataset in ("wdbc", "banknote"):
    for seed in (7, 19, 43):
        entry = study.run(dataset, seed, study.ROOT / ".state/onnx-public-data", check_local_freshness=True)
        result["runs"].append(entry)
        print(dataset, seed, entry["local_freshness"], flush=True)
(HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")
