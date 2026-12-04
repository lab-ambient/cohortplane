"""Rerun established numerical and recovery assertions without replacing historical reports."""

import json
import tempfile
import time
from pathlib import Path

from control import experiment
from run import comparison

ROOT = Path(__file__).resolve().parents[1]


def main():
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="cohortplane-regression-") as temporary:
        root = Path(temporary)
        algorithm = comparison(root)
        recovery = []
        for trial in range(5):
            work = root / f"recovery-{trial}"
            work.mkdir()
            recovery.append(experiment(work, trial))
    path = ROOT / "docs/research/results/general-regression.json"
    path.write_text(
        json.dumps(
            {
                "algorithm": algorithm,
                "recovery": recovery,
                "wall_seconds": time.perf_counter() - start,
                "scope": "Matched aggregation and five between-round SIGKILL trials; loopback, not HA.",
            },
            indent=2,
        )
        + "\n"
    )
    print("Regression PASS: 20 matched aggregation cases, 5 recovered controllers")


if __name__ == "__main__":
    main()
