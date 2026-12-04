"""Synthetic numeric cohorts for infrastructure acceptance; no clinical claims."""

import csv
import random
from pathlib import Path


def write_cohort(path, seed=1, count=160):
    rng = random.Random(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["subject_id", "split", "radius", "texture", "label"])
        for i in range(count):
            radius, texture = rng.uniform(-1, 1), rng.uniform(-1, 1)
            label = int(radius + 0.6 * texture + rng.uniform(-0.15, 0.15) > 0)
            writer.writerow(
                [
                    f"synthetic-{seed}-{i}",
                    "test" if i % 4 == 0 else "train",
                    round(radius, 6),
                    round(texture, 6),
                    label,
                ]
            )
