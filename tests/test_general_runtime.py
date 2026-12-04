import csv
import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from cohortplane.contracts import ModelSpec
from cohortplane.control.store import Store
from cohortplane.node.kernels import NodeRefusal, execute, load_dataset


def test_read_snapshot_does_not_wait_for_writer_and_cannot_mutate(tmp_path):
    store = Store(tmp_path / "store.db")
    with store.tx() as db:
        db.execute("INSERT INTO meta VALUES ('probe','committed')")
    with store.tx() as writer:
        writer.execute("UPDATE meta SET value='uncommitted' WHERE key='probe'")

        def read():
            with store.read() as db:
                with pytest.raises(sqlite3.OperationalError):
                    db.execute("DELETE FROM meta")
                return db.execute("SELECT value FROM meta WHERE key='probe'").fetchone()[0]

        with ThreadPoolExecutor() as pool:
            assert pool.submit(read).result(timeout=2) == "committed"
    with store.read() as db:
        assert db.execute("SELECT value FROM meta WHERE key='probe'").fetchone()[0] == "uncommitted"


@pytest.mark.parametrize("features", [1, 16, 32])
def test_accelerated_kernel_matches_scalar_and_retains_guards(tmp_path, features):
    pytest.importorskip("numpy")
    names = [f"x{i}" for i in range(features)]
    path = tmp_path / "records.csv"
    with path.open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["record_id", "split", *names, "label"])
        for i in range(80):
            values = [((i * (j + 3)) % 21 - 10) / 2 for j in range(features)]
            writer.writerow([f"asset-{i}", "train", *values, int(sum(values) > 0)])
    version = hashlib.sha256(path.read_bytes()).hexdigest()
    source = {"path": str(path), "features": names}
    task = {
        "operation": "train",
        "model": {"features": names, "weights": [19.0] * features, "intercept": -19},
        "dataset_version": version,
        "min_subjects": 5,
        "epochs": 20,
        "learning_rate": 0.5,
    }
    policy = {"kernels": ["train"], "allow_weight_export": True}
    scalar = execute(task, source, policy)
    accelerated = execute(task, {**source, "compute_backend": "numpy"}, policy)
    assert accelerated["weights"] == pytest.approx(scalar["weights"], abs=1e-10)
    assert accelerated["intercept"] == pytest.approx(scalar["intercept"], abs=1e-10)
    for backend in ["scalar", "numpy"]:
        ds = {**source, "compute_backend": backend}
        with pytest.raises(NodeRefusal, match="policy_denied"):
            execute(task, ds, {"kernels": ["train"], "allow_weight_export": False})
        with pytest.raises(NodeRefusal, match="dataset_changed"):
            execute({**task, "dataset_version": "0" * 64}, ds, policy)
        with pytest.raises(NodeRefusal, match="policy_denied"):
            execute(
                {**task, "evidence_context": {"measurement_id": "other", "cohort_id": "other"}}, ds, policy
            )


def test_generic_record_ids_preserve_split_leakage_protection(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("record_id,split,x,label\nasset-1,train,1,1\nasset-1,test,1,1\n")
    with pytest.raises(NodeRefusal, match="invalid_dataset"):
        load_dataset(path, ["x"])
    with pytest.raises(ValueError, match="Reserved"):
        ModelSpec(features=["record_id"], weights=[0])
