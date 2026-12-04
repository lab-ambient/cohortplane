"""Exercise the isolated local Compose network without printing its credentials."""

import json
import subprocess
import time
import uuid

import httpx

from cohortplane.sdk import Client


def main():
    token = subprocess.check_output(
        ["docker", "compose", "exec", "-T", "control", "cat", "/state/owner.token"], text=True
    ).strip()
    client = Client("http://127.0.0.1:8788", token)
    client.project = client.list_projects()[0]["id"]
    for _ in range(60):
        nodes = client.list("nodes")
        if len(nodes) == 2 and all(n["online"] for n in nodes):
            break
        time.sleep(0.5)
    else:
        raise TimeoutError("Compose nodes did not connect")
    model = client.list("models")[-1]
    spec = {
        "name": "Compose acceptance",
        "operation": "train",
        "model_id": model["id"],
        "node_ids": [n["id"] for n in nodes],
        "dataset_id": "health-cohort",
        "rounds": 3,
        "epochs": 10,
        "learning_rate": 0.5,
    }

    def finish(rid):
        for _ in range(120):
            run = client.run(rid)
            if run["status"] != "running":
                assert run["status"] == "succeeded", run["status"]
                return run
            time.sleep(0.3)
        raise TimeoutError("Compose workers did not finish")

    train = finish(client.submit(spec, str(uuid.uuid4()))["id"])
    evaluation = finish(
        client.submit(
            {**spec, "operation": "evaluate", "rounds": 1, "model_id": train["output_model_id"]},
            str(uuid.uuid4()),
        )["id"]
    )
    assert evaluation["summary"]["n"] == 80
    assert evaluation["summary"]["accuracy"] > 0.8
    deployment = client.deploy("compose-model", train["output_model_id"], [n["id"] for n in nodes])
    inference_token = subprocess.check_output(
        ["docker", "compose", "exec", "-T", "inference", "cat", "/node/inference.token"], text=True
    ).strip()
    response = httpx.post(
        "http://127.0.0.1:8791/predict/" + deployment["id"],
        headers={"Authorization": "Bearer " + inference_token},
        json={"features": {"radius": 0.5, "texture": 0.5}},
    )
    assert response.status_code == 200 and response.json()["prediction"] == 1
    print(
        json.dumps(
            {
                "compose": "passed",
                "nodes": 2,
                "training_rounds": 3,
                "evaluation": evaluation["summary"],
                "local_inference": "passed",
            }
        )
    )
    client.close()


if __name__ == "__main__":
    main()
