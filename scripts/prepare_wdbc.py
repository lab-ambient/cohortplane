"""Download UCI WDBC and create reproducible, disjoint simulated sites.

Wolberg et al. (1993), DOI 10.24432/C5DW2B, CC BY 4.0.
This is one public dataset partitioned into two sites, not external hospital validation.
"""

import csv
import hashlib
import io
import json
from pathlib import Path

import httpx

URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/breast-cancer-wisconsin/wdbc.data"


def prepare(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    response = httpx.get(URL, follow_redirects=True, timeout=30)
    response.raise_for_status()
    raw = response.content
    checksum = hashlib.sha256(raw).hexdigest()
    if checksum != "d606af411f3e5be8a317a5a8b652b425aaf0ff38ca683d5327ffff94c3695f4a":
        raise ValueError("Upstream data digest changed; review before accepting a new version")
    rows = list(csv.reader(io.StringIO(raw.decode())))
    if len(rows) != 569 or any(len(r) != 32 for r in rows):
        raise ValueError("Unexpected upstream dataset shape")
    sites = [[], []]
    for r in rows:
        h = hashlib.sha256(("cohortplane-wdbc-v1:" + r[0]).encode()).digest()
        split = "test" if h[1] % 4 == 0 else "train"
        # Fixed public feature transform; no statistics fitted on held-out labels or records.
        sites[h[0] % 2].append(
            [r[0], split, (float(r[2]) - 15) / 10, (float(r[3]) - 20) / 10, int(r[1] == "M")]
        )
    counts = []
    for i, site in enumerate(sites):
        path = root / f"site-{i + 1}.csv"
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["subject_id", "split", "radius", "texture", "label"])
            writer.writerows(site)
        counts.append(
            {
                "site": i + 1,
                "train": sum(r[1] == "train" for r in site),
                "test": sum(r[1] == "test" for r in site),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    provenance = {
        "source": URL,
        "doi": "10.24432/C5DW2B",
        "license": "CC BY 4.0",
        "sha256": checksum,
        "records": len(rows),
        "sites": counts,
        "scope": "Two simulated sites from one public dataset; two features; no clinical validation.",
    }
    (root / "provenance.json").write_text(json.dumps(provenance, indent=2))
    return provenance


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--output", default=".state/wdbc")
    args = p.parse_args()
    print(json.dumps(prepare(args.output), indent=2))
