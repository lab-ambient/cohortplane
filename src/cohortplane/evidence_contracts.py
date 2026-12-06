"""Versioned evidence protocol. No dependency on storage or a model runtime."""

from typing import Annotated, Literal

from pydantic import Field, FiniteFloat, model_validator

from cohortplane.contracts import Contract, Slug

ID = Annotated[str, Field(min_length=1, max_length=80)]
Text = Annotated[str, Field(min_length=1, max_length=300)]


class MeasurementField(Contract):
    name: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")]
    unit: Text
    method: Text
    window_seconds: int = Field(ge=1, le=31536000)


class MeasurementInput(Contract):
    name: Text
    device: Text
    firmware: Text
    fields: list[MeasurementField] = Field(min_length=1, max_length=32)
    supersedes: ID | None = None

    @model_validator(mode="after")
    def unique(self):
        if len({x.name for x in self.fields}) != len(self.fields):
            raise ValueError("Measurement field names must be unique")
        return self


class CohortInput(Contract):
    name: Text
    definition: Text
    inclusion: list[Text] = Field(min_length=1, max_length=20)
    exclusion: list[Text] = Field(default_factory=list, max_length=20)
    supersedes: ID | None = None


class EvidenceRule(Contract):
    metric: Literal["accuracy", "brier", "log_loss"]
    operator: Literal["gte", "lte"]
    threshold: Annotated[FiniteFloat, Field(ge=0, le=100)]


class ScopeInput(Contract):
    name: Text
    capability: Slug
    model_id: ID
    measurement_id: ID
    cohort_id: ID
    dataset_id: Slug
    node_ids: list[ID] = Field(min_length=1, max_length=32)
    rules: list[EvidenceRule] = Field(min_length=1, max_length=10)
    min_records_per_node: int = Field(default=10, ge=5, le=10000)
    valid_for_seconds: int = Field(default=86400, ge=60, le=31536000)
    freshness_max_age_seconds: int | None = Field(default=None, ge=1, le=30)
    priority: int = Field(default=50, ge=1, le=100)
    cost_per_node: int = Field(default=1, ge=1, le=10000)

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.node_ids)) != len(self.node_ids):
            raise ValueError("Duplicate nodes")
        return self


class PlanInput(Contract):
    name: Text
    scope_ids: list[ID] = Field(min_length=1, max_length=32)
    budget: int = Field(ge=1, le=320000)

    @model_validator(mode="after")
    def unique(self):
        if len(set(self.scope_ids)) != len(self.scope_ids):
            raise ValueError("Duplicate scopes")
        return self


class GovernanceInput(Contract):
    require_evidence: bool
