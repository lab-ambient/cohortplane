import hashlib

import pytest
from fastapi.testclient import TestClient
from test_platform import finish, submit, system  # noqa: F401

from cohortplane.contracts import parse_model
from cohortplane.node.kernels import NodeRefusal
from cohortplane.node.onnx_runtime import TrustedOnnxRuntime
from cohortplane.node.serving import create_serving_app

onnx = pytest.importorskip("onnx")
pytest.importorskip("onnxruntime")


def artifact(tmp_path):
    from onnx import TensorProto, helper

    graph = helper.make_graph(
        [
            helper.make_node("Neg", ["x"], ["negative"]),
            helper.make_node("Concat", ["negative", "x"], ["logits"], axis=1),
            helper.make_node("Softmax", ["logits"], ["probabilities"], axis=1),
        ],
        "test",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 1])],
        [helper.make_tensor_value_info("probabilities", TensorProto.FLOAT, [1, 2])],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)], ir_version=9)
    path = tmp_path / "model.onnx"
    path.write_bytes(model.SerializeToString())
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    spec = parse_model(
        dict(
            kind="onnx-binary-v1",
            features=["x"],
            artifact_sha256=checksum,
            input_name="x",
            output_name="probabilities",
        )
    ).model_dump()
    return path, checksum, spec


def test_pinned_runtime_refuses_missing_changed_and_bad_contract(tmp_path):
    path, checksum, spec = artifact(tmp_path)
    runtime = TrustedOnnxRuntime({checksum: str(path)})
    assert runtime.prepare(spec)([1]) == pytest.approx(0.880797, abs=1e-6)
    with pytest.raises(NodeRefusal):
        TrustedOnnxRuntime({}).prepare(spec)
    for change in [{"input_name": "other"}, {"features": ["x", "y"]}, {"output_name": "logits"}]:
        with pytest.raises(NodeRefusal):
            runtime.prepare({**spec, **change})
    with pytest.raises(NodeRefusal):
        runtime.prepare(spec)([float("nan")])
    path.write_bytes(b"changed")
    with pytest.raises(NodeRefusal):
        runtime.prepare(spec)


def test_real_control_node_serving_path_and_training_refusal(system):  # noqa: F811
    c, h, root, _, nodes, _, directory = system
    path, checksum, spec = artifact(directory)
    model = c.post(root + "/models", headers=h, json={"name": "onnx", "spec": spec})
    assert model.status_code == 201, model.text
    mid = model.json()["id"]
    for node in nodes:
        node.onnx_runtime = TrustedOnnxRuntime({checksum: str(path)})
    run = finish(system, submit(system, model_id=mid).json()["id"])
    assert run["status"] == "succeeded"
    assert run["summary"]["accuracy"] == pytest.approx(0.9)
    rejected = submit(system, "train", model_id=mid)
    assert rejected.status_code == 409 and "model_training_unsupported" in rejected.text
    deployment = c.post(
        root + "/deployments",
        headers=h,
        json={"name": "onnx-test", "model_id": mid, "node_ids": [n.config["node_id"] for n in nodes]},
    )
    assert deployment.is_success, deployment.text
    client = TestClient(create_serving_app(nodes[0], "a" * 40))
    route = "/predict/" + deployment.json()["id"]
    kwargs = {"headers": {"Authorization": "Bearer " + "a" * 40}, "json": {"features": {"x": 1}}}
    assert client.post(route, **kwargs).json()["prediction"] == 1
    path.write_bytes(b"changed")
    assert client.post(route, **kwargs).status_code == 503


def test_external_custom_control_flow_and_bad_probabilities(tmp_path):
    from onnx import TensorProto, helper

    path, _, spec = artifact(tmp_path)
    original = onnx.load(path)
    for mutation in ["external", "external_attribute", "custom", "loop"]:
        graph = onnx.ModelProto()
        graph.CopyFrom(original)
        if mutation == "external":
            tensor = TensorProto(
                name="external", data_type=TensorProto.FLOAT, dims=[1], data_location=TensorProto.EXTERNAL
            )
            tensor.external_data.add(key="location", value="outside.bin")
            graph.graph.initializer.append(tensor)
        elif mutation == "external_attribute":
            tensor = TensorProto(
                name="constant", data_type=TensorProto.FLOAT, dims=[1], data_location=TensorProto.EXTERNAL
            )
            tensor.external_data.add(key="location", value="outside.bin")
            graph.graph.node.append(helper.make_node("Constant", [], ["external_constant"], value=tensor))
        elif mutation == "custom":
            graph.graph.node[0].domain = "untrusted.extension"
        else:
            graph.graph.node[0].op_type = "Loop"
        path.write_bytes(graph.SerializeToString())
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        with pytest.raises(NodeRefusal):
            TrustedOnnxRuntime({checksum: str(path)}).prepare({**spec, "artifact_sha256": checksum})
    graph = helper.make_graph(
        [helper.make_node("Concat", ["x", "x"], ["probabilities"], axis=1)],
        "bad",
        [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 1])],
        [helper.make_tensor_value_info("probabilities", TensorProto.FLOAT, [1, 2])],
    )
    path.write_bytes(
        helper.make_model(
            graph, opset_imports=[helper.make_opsetid("", 18)], ir_version=9
        ).SerializeToString()
    )
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    predict = TrustedOnnxRuntime({checksum: str(path)}).prepare({**spec, "artifact_sha256": checksum})
    with pytest.raises(NodeRefusal):
        predict([1])
