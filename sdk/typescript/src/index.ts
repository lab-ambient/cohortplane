export type LogisticModelSpec = {
  kind: "logistic-v1";
  features: string[];
  weights: number[];
  intercept: number;
  threshold: number;
};
export type OnnxModelSpec = {
  kind: "onnx-binary-v1";
  features: string[];
  artifact_sha256: string;
  input_name: string;
  output_name: string;
  positive_class_index?: 0 | 1;
  threshold?: number;
};
export type ModelSpec = LogisticModelSpec | OnnxModelSpec;
export type RunSpec = {
  scope_id?: string;
  name: string;
  operation: "evaluate" | "train";
  model_id: string;
  node_ids: string[];
  dataset_id: string;
  rounds?: number;
  epochs?: number;
  learning_rate?: number;
  min_subjects?: number;
};
export class Cohortplane {
  constructor(
    private url: string,
    private token: string,
    public project: string,
  ) {}
  async request<T>(
    method: string,
    path: string,
    body?: unknown,
    idempotencyKey?: string,
  ): Promise<T> {
    const response = await fetch(`${this.url.replace(/\/$/, "")}${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${this.token}`,
        "Content-Type": "application/json",
        ...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
      redirect: "error",
    });
    if (!response.ok)
      throw new Error(
        `Cohortplane ${response.status}: ${await response.text()}`,
      );
    return response.json() as Promise<T>;
  }
  list<T>(
    resource: "nodes" | "models" | "runs" | "deployments" | "apps" | "audit",
  ): Promise<T[]> {
    return this.request(
      "GET",
      `/api/projects/${encodeURIComponent(this.project)}/${resource}`,
    );
  }
  submit<T>(spec: RunSpec, key: string): Promise<T> {
    return this.request(
      "POST",
      `/api/projects/${encodeURIComponent(this.project)}/runs`,
      spec,
      key,
    );
  }
  registerModel<T>(name: string, spec: ModelSpec): Promise<T> {
    return this.request(
      "POST",
      `/api/projects/${encodeURIComponent(this.project)}/models`,
      { name, spec },
    );
  }
  cancel<T>(id: string): Promise<T> {
    return this.request(
      "POST",
      `/api/projects/${encodeURIComponent(this.project)}/runs/${encodeURIComponent(id)}/cancel`,
    );
  }
  evidenceWorkspace<T>(): Promise<T> { return this.request("GET", this.evidencePath("evidence-workspace")); }
  registerMeasurement<T>(spec: MeasurementSpec): Promise<T> { return this.request("POST", this.evidencePath("measurements"), spec); }
  registerCohort<T>(spec: CohortSpec): Promise<T> { return this.request("POST", this.evidencePath("cohorts"), spec); }
  registerScope<T>(spec: ScopeSpec): Promise<T> { return this.request("POST", this.evidencePath("scopes"), spec); }
  capabilityDecision(scopeId: string): Promise<CapabilityDecision> { return this.request("GET", this.evidencePath(`scopes/${encodeURIComponent(scopeId)}/decision`)); }
  planValidation<T>(name: string, scope_ids: string[], budget: number): Promise<T> { return this.request("POST", this.evidencePath("validation-plans"), {name, scope_ids, budget}); }
  executePlan<T>(id: string): Promise<T> { return this.request("POST", this.evidencePath(`validation-plans/${encodeURIComponent(id)}/execute`)); }
  setGovernance<T>(require_evidence: boolean): Promise<T> { return this.request("PUT", this.evidencePath("governance-policy"), {require_evidence}); }
  deploy<T>(name: string, model_id: string, node_ids: string[], scope_id?: string): Promise<T> { return this.request("POST", this.evidencePath("deployments"), {name, model_id, node_ids, scope_id}); }
  revokeEvidenceResource<T>(kind: "measurement"|"cohort"|"scope"|"evidence", id: string): Promise<T> { return this.request("POST", this.evidencePath(`evidence-resources/${kind}/${encodeURIComponent(id)}/revoke`)); }
  private evidencePath(path: string): string { return `/api/projects/${encodeURIComponent(this.project)}/${path}`; }

}

export type MeasurementSpec = {name: string; device: string; firmware: string; fields: {name:string;unit:string;method:string;window_seconds:number}[]; supersedes?: string};
export type CohortSpec = {name:string;definition:string;inclusion:string[];exclusion?:string[];supersedes?:string};
export type ScopeSpec = {name:string;capability:string;model_id:string;measurement_id:string;cohort_id:string;dataset_id:string;node_ids:string[];rules:{metric:"accuracy"|"brier"|"log_loss";operator:"gte"|"lte";threshold:number}[];min_records_per_node?:number;valid_for_seconds?:number;priority?:number;cost_per_node?:number;freshness_max_age_seconds?:number|null};
export type CapabilityDecision = {scope_id:string;capability:string;status:"eligible"|"blocked";reasons:string[];evidence_id:string|null;expires_at:number|null;next_action:string;meaning:string};
