"""Fail CI when the checked-in wire reference drifts from executable contracts."""

import json
import tempfile
from pathlib import Path

from cohortplane.contracts import (
    APPS,
    Completion,
    DeploymentInput,
    Heartbeat,
    ModelSpec,
    OnnxModelSpec,
    PredictionInput,
    RunInput,
)
from cohortplane.control.api import create_app
from cohortplane.evidence_contracts import (
    CohortInput,
    GovernanceInput,
    MeasurementInput,
    PlanInput,
    ScopeInput,
)

for name, value in APPS.items():
    assert json.loads(Path("apps", name, "manifest.json").read_text()) == value, name
for model in [
    RunInput,
    ModelSpec,
    OnnxModelSpec,
    Completion,
    Heartbeat,
    PredictionInput,
    DeploymentInput,
    MeasurementInput,
    CohortInput,
    ScopeInput,
    PlanInput,
    GovernanceInput,
]:
    assert (
        json.loads(Path("docs/contracts", model.__name__ + ".json").read_text()) == model.model_json_schema()
    )
with tempfile.TemporaryDirectory() as d:
    assert json.loads(Path("docs/openapi.json").read_text()) == create_app(Path(d) / "control.db").openapi()
print("Contracts PASS: app manifests, JSON schemas and OpenAPI match executable contracts.")
