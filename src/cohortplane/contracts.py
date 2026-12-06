"""Wire contracts: no framework, storage or node-runtime dependencies."""

import hashlib
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

Slug = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{1,47}$")]
Number = Annotated[FiniteFloat, Field(ge=-20, le=20)]


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelSpec(Contract):
    kind: Literal["logistic-v1"] = "logistic-v1"
    features: list[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")]] = Field(
        min_length=1, max_length=32
    )
    weights: list[Number] = Field(min_length=1, max_length=32)
    intercept: Number = 0
    threshold: Annotated[FiniteFloat, Field(gt=0, lt=1)] = 0.5

    @model_validator(mode="after")
    def shape(self):
        if len(self.features) != len(self.weights) or len(set(self.features)) != len(self.features):
            raise ValueError("Unique feature names and one weight per feature are required")
        if set(self.features) & {"subject_id", "record_id", "split", "label"}:
            raise ValueError("Reserved dataset columns cannot be model features")
        return self


class OnnxModelSpec(Contract):
    """A hash reference to administrator-provisioned bytes, never an upload or URL."""

    kind: Literal["onnx-binary-v1"]
    features: list[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")]] = Field(
        min_length=1, max_length=32
    )
    artifact_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    input_name: str = Field(min_length=1, max_length=128)
    output_name: str = Field(min_length=1, max_length=128)
    positive_class_index: Literal[0, 1] = 1
    threshold: Annotated[FiniteFloat, Field(gt=0, lt=1)] = 0.5

    @model_validator(mode="after")
    def shape(self):
        if len(set(self.features)) != len(self.features) or set(self.features) & {
            "subject_id",
            "record_id",
            "split",
            "label",
        }:
            raise ValueError("Unique non-reserved feature names are required")
        return self


def parse_model(value):
    cls = OnnxModelSpec if value.get("kind") == "onnx-binary-v1" else ModelSpec
    return cls.model_validate(value)


class RegisterModel(Contract):
    name: str = Field(min_length=1, max_length=100)
    spec: ModelSpec | OnnxModelSpec


class ProjectInput(Contract):
    name: str = Field(min_length=1, max_length=100)


class TokenInput(Contract):
    name: str = Field(min_length=1, max_length=80)
    role: Literal["reader", "operator", "admin"]


class NodeInput(Contract):
    name: str = Field(min_length=1, max_length=80)


class DatasetInfo(Contract):
    measurement_id: str | None = Field(default=None, min_length=1, max_length=80)
    cohort_id: str | None = Field(default=None, min_length=1, max_length=80)
    id: Slug
    version: str = Field(pattern=r"^[a-f0-9]{64}$")
    features: list[str] = Field(min_length=1, max_length=32)
    synthetic: bool = False
    provenance: str = Field(default="Operator-managed dataset; provenance not supplied.", max_length=400)


class Heartbeat(Contract):
    datasets: list[DatasetInfo] = Field(max_length=100)
    kernels: list[Literal["evaluate", "train"]] = Field(min_length=1, max_length=2)
    runtime: Literal["trusted-logistic-v1", "trusted-onnx-binary-v1"] = "trusted-logistic-v1"


class RunInput(Contract):
    scope_id: str | None = Field(default=None, min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=100)
    operation: Literal["evaluate", "train"]
    model_id: str = Field(min_length=1, max_length=80)
    node_ids: list[str] = Field(min_length=1, max_length=32)
    dataset_id: Slug
    rounds: int = Field(default=1, ge=1, le=10)
    epochs: int = Field(default=5, ge=1, le=20)
    learning_rate: Annotated[FiniteFloat, Field(gt=0, le=1)] = 0.05
    min_subjects: int = Field(default=10, ge=5, le=10000)

    @model_validator(mode="after")
    def unique_nodes(self):
        if len(set(self.node_ids)) != len(self.node_ids):
            raise ValueError("Duplicate nodes are not allowed")
        if self.operation == "evaluate" and self.rounds != 1:
            raise ValueError("Evaluation has one round")
        if self.operation == "train" and len(self.node_ids) < 2:
            raise ValueError("Federated training needs at least two nodes")
        return self


class Result(Contract):
    n: int = Field(ge=1, le=10000)
    subjects: int = Field(ge=5, le=10000)
    tp: int = Field(default=0, ge=0, le=10000)
    tn: int = Field(default=0, ge=0, le=10000)
    fp: int = Field(default=0, ge=0, le=10000)
    fn: int = Field(default=0, ge=0, le=10000)
    brier_sum: Annotated[FiniteFloat, Field(ge=0, le=10000)] = 0
    loss_sum: Annotated[FiniteFloat, Field(ge=0, le=300000)] = 0
    weights: list[Number] | None = Field(default=None, max_length=32)
    intercept: Number | None = None
    dataset_version: str = Field(pattern=r"^[a-f0-9]{64}$")


class Completion(Contract):
    lease_id: str = Field(max_length=80)
    result: Result


class Failure(Contract):
    lease_id: str = Field(max_length=80)
    code: Literal["policy_denied", "dataset_changed", "invalid_dataset", "execution_failed"]


class LeaseRenewal(Contract):
    lease_id: str = Field(max_length=80)


class DeploymentInput(Contract):
    scope_id: str | None = Field(default=None, min_length=1, max_length=80)
    name: Slug
    model_id: str = Field(max_length=80)
    node_ids: list[str] = Field(min_length=1, max_length=32)


class PredictionInput(Contract):
    freshness_id: str | None = Field(default=None, min_length=1, max_length=80)
    measurement_id: str | None = Field(default=None, min_length=1, max_length=80)
    cohort_id: str | None = Field(default=None, min_length=1, max_length=80)
    features: dict[str, Annotated[FiniteFloat, Field(ge=-10, le=10)]]


APPS = {
    "evaluation": {
        "id": "evaluation",
        "name": "Evaluation",
        "operations": ["evaluate"],
        "description": "Replay an immutable model against node-local test cohorts.",
    },
    "federation": {
        "id": "federation",
        "name": "Federation",
        "operations": ["train"],
        "description": "Bounded logistic FedAvg with explicit model-weight export.",
    },
    "serving": {
        "id": "serving",
        "name": "Serving",
        "operations": ["deploy"],
        "description": "Versioned deployments for authenticated node-local inference.",
    },
}
