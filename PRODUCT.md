# Cohortplane

A research control plane for evaluation evidence and deployment gates. The current runtime supports bounded federated logistic training, plus opt-in pinned ONNX binary evaluation and node-local inference. Model teams coordinate work across independent data owners. Nodes retain raw records and enforce local policy. Somafold is a possible client, not a dependency.

## Product contract
English developer console, Python/TypeScript SDKs, CLI, authenticated HTTP API, durable jobs, signed leases, independently running outbound-polling nodes, immutable model versions, application manifests, aggregate-only result schemas and audit trail. Synthetic examples demonstrate infrastructure, not clinical performance. No arbitrary remote code execution; operators install trusted kernels.

## Boundaries
Supported models are bounded binary logistic regression and opt-in pinned ONNX binary classifiers over numeric feature tables. ONNX training is not implemented. Federated averaging is not secure aggregation or differential privacy. Local data residency does not establish legal compliance or prevent model leakage. No hospital integration, clinical validation or managed cloud service is claimed. Record implemented scope and remaining production gates explicitly.

## Visual authority
Inherit Lab Ambient's porcelain, graphite, slate, Manrope and fine rules from Somafold/Kerneloom. New identity: connected planes, distinct from Somafold folded S. Operate mode: launch an experiment, inspect node results, and understand why a job failed. No invented metrics or fake live activity.

## Evidence-driven execution

Implemented applicability scopes connect versioned measurement and declared cohort definitions, actual node evaluations, budgeted validation plans and runtime deployment gates. Evidence and Validation are operator workspaces; all user-facing copy remains English. Deterministic planning and declared membership must not be presented as learned experimental design or verified clinical validity.

## Domain-neutral infrastructure

Cohortplane serves teams coordinating tabular AI across independent data owners. Health is one example domain alongside document authentication and product quality. Core policy, scheduling, evidence and serving have no clinical dependency. Generic record IDs retain the legacy subject_id format for compatibility. The shipped runtime supports bounded logistic binary classification (with optional NumPy training acceleration) and opt-in pinned ONNX binary evaluation/serving. It is not an arbitrary-model runtime. The Experiments site page publishes reproducible measured results and explicit test boundaries, with English interactive comparisons in the existing visual system.

## Release positioning

Audience: model teams working across independent data owners. Promise: evaluate locally, track where evidence applies, and enforce that recorded evidence when resolving scoped deployments. Category: self-hosted evidence and deployment control plane. Current strengths are integrated contracts and enforcement, not an exclusive learning algorithm or proven overall competitive lead. Do not describe this research release as general-purpose or enterprise-complete.

## Public positioning contract

A research control plane for evaluation evidence and deployment gates.

Primary audience: Research engineers exploring how model evaluations, dataset versions and applicability rules should govern deployment across independent data owners.

Lead with this user value: Connect per-site evaluations to explicit deployment decisions. Reproduce allow → invalidate → block → revalidate → allow, with versioned definitions, local node policies and an audit trail.

Research software. The shipped runtime supports trusted logistic models and opt-in, administrator-provisioned ONNX binary classifiers on numeric tables. It is not an arbitrary-model runner. Data staying at a node does not establish privacy: secure aggregation and differential privacy are not implemented.

The maintained [positioning and public copy](docs/positioning.md) defines supported claims, fit, evidence and the next external validation priority. User time savings and adoption advantages remain hypotheses until measured.
