export type ModelSpec = {
  kind: "logistic-v1";
  features: string[];
  weights: number[];
  intercept: number;
  threshold: number;
};
export type RunSpec = {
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
}
