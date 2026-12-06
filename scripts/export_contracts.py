"""Regenerate reviewed wire references after a contract change."""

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

MODELS = [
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
]


def main():
    for name, value in APPS.items():
        Path("apps", name, "manifest.json").write_text(json.dumps(value, indent=2) + "\n")
    for model in MODELS:
        Path("docs/contracts", model.__name__ + ".json").write_text(
            json.dumps(model.model_json_schema(), indent=2) + "\n"
        )
    with tempfile.TemporaryDirectory() as d:
        Path("docs/openapi.json").write_text(
            json.dumps(create_app(Path(d) / "control.db").openapi(), indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
