"""Opt-in administrator-trusted ONNX. Not a sandbox for hostile model files."""

import hashlib
import threading
from pathlib import Path

from .kernels import NodeRefusal

MAX_BYTES = 64 * 1024 * 1024


class TrustedOnnxRuntime:
    def __init__(self, artifacts):
        self.artifacts = dict(artifacts)
        self.sessions = {}
        self.lock = threading.Lock()

    def prepare(self, model):
        try:
            return self._prepare(model)
        except NodeRefusal:
            raise
        except Exception:
            # File paths, model contents and runtime errors stay node-local.
            raise NodeRefusal("execution_failed") from None

    def _prepare(self, model):
        checksum = model["artifact_sha256"]
        if checksum not in self.artifacts:
            raise NodeRefusal("policy_denied")
        # Read verified bytes on every evaluation/prediction; never trust stat()
        # alone and never let ORT resolve a substituted path after verification.
        with Path(self.artifacts[checksum]).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES or hashlib.sha256(raw).hexdigest() != checksum:
            raise NodeRefusal("execution_failed")
        import numpy as np
        import onnx
        import onnxruntime as ort

        with self.lock:
            if checksum not in self.sessions:
                graph = onnx.load_model_from_string(raw)
                if (
                    graph.functions
                    or len(graph.graph.node) > 4096
                    or graph.graph.sparse_initializer
                    or any(
                        t.external_data or t.data_location == onnx.TensorProto.EXTERNAL
                        for t in graph.graph.initializer
                    )
                    or any(
                        n.domain not in {"", "ai.onnx", "ai.onnx.ml"}
                        or n.op_type in {"Loop", "Scan", "If"}
                        or any(
                            a.type
                            in {
                                onnx.AttributeProto.GRAPH,
                                onnx.AttributeProto.GRAPHS,
                                onnx.AttributeProto.SPARSE_TENSOR,
                                onnx.AttributeProto.SPARSE_TENSORS,
                            }
                            or (
                                a.type == onnx.AttributeProto.TENSOR
                                and (a.t.external_data or a.t.data_location == onnx.TensorProto.EXTERNAL)
                            )
                            or (
                                a.type == onnx.AttributeProto.TENSORS
                                and any(
                                    t.external_data or t.data_location == onnx.TensorProto.EXTERNAL
                                    for t in a.tensors
                                )
                            )
                            for a in n.attribute
                        )
                        for n in graph.graph.node
                    )
                ):
                    raise NodeRefusal("policy_denied")
                onnx.checker.check_model(graph)
                options = ort.SessionOptions()
                options.intra_op_num_threads = options.inter_op_num_threads = 1
                session = ort.InferenceSession(raw, sess_options=options, providers=["CPUExecutionProvider"])
                # Bound the cache to avoid accumulating arbitrary registered models.
                if len(self.sessions) >= 8:
                    self.sessions.pop(next(iter(self.sessions)))
                self.sessions[checksum] = session
            session = self.sessions[checksum]
        inputs, outputs = session.get_inputs(), {o.name: o for o in session.get_outputs()}
        output = outputs.get(model["output_name"])
        if (
            len(inputs) != 1
            or inputs[0].name != model["input_name"]
            or inputs[0].type != "tensor(float)"
            or inputs[0].shape != [1, len(model["features"])]
            or output is None
            or output.type != "tensor(float)"
            or output.shape != [1, 2]
        ):
            raise NodeRefusal("policy_denied")

        def predict(values):
            try:
                x = np.asarray(values, dtype=np.float32)
                if x.shape != (len(model["features"]),) or not np.isfinite(x).all() or (abs(x) > 10).any():
                    raise ValueError("input")
                p = session.run([model["output_name"]], {model["input_name"]: x.reshape(1, -1)})[0]
                if (
                    p.shape != (1, 2)
                    or not np.isfinite(p).all()
                    or (p < 0).any()
                    or (p > 1).any()
                    or not np.isclose(p.sum(), 1, atol=1e-5)
                ):
                    raise ValueError("probability")
                return float(p[0, model["positive_class_index"]])
            except Exception:
                raise NodeRefusal("execution_failed") from None

        return predict
