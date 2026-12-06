# Cohortplane positioning and public copy

## Positioning

**Keep model use tied to current evidence.**

A research control plane for evaluation evidence and deployment gates.

## Who it serves

Research engineers exploring how model evaluations, dataset versions and applicability rules should govern deployment across independent data owners.

## Practical value

Connect per-site evaluations to explicit deployment decisions. Reproduce allow → invalidate → block → revalidate → allow, with versioned definitions, local node policies and an audit trail.

## When to choose it

Use it to study and extend evidence-to-serving rules in a runnable reference workflow. If your primary need is general federated model training, choose an established execution framework; integrations with those engines are not shipped.

## Current boundary

Research software. The shipped runtime supports trusted logistic models and opt-in, administrator-provisioned ONNX binary classifiers on numeric tables. It is not an arbitrary-model runner. Data staying at a node does not establish privacy: secure aggregation and differential privacy are not implemented.

## Evidence behind the claim

Public-data examples simulate sites from one dataset. Matched FedAvg and policy-adapter comparisons agree with their controls. These establish scoped reproducibility and rule behavior, not external-site validation or overall competitive superiority.

[Evidence lifecycle](evidence.md) · [Implemented scope](status.md) · [Fair comparison](research/fair-comparison.md)

## Reusable public copy

Repository description:

> Evaluate logistic and pinned ONNX binary models across independent data nodes and block governed model use when recorded evidence expires, changes or is revoked.

Directory or launch introduction:

> Connect per-site evaluations to explicit deployment decisions. Reproduce allow → invalidate → block → revalidate → allow, with versioned definitions, local node policies and an audit trail. Research software. The shipped runtime supports trusted logistic models and opt-in, administrator-provisioned ONNX binary classifiers on numeric tables. It is not an arbitrary-model runner. Data staying at a node does not establish privacy: secure aggregation and differential privacy are not implemented.

Feedback request:

> Try the documented workflow with your own supported inputs. Tell us what you were trying to do, where setup or integration failed, and whether the output was useful. Reproducible failures are useful feedback.

## Claims to avoid

General-purpose distributed AI platform; enterprise-ready governance; privacy-preserving training without qualifications; verified cohort membership; clinical or regulatory certification.

Describe implemented capabilities as implemented, repository measurements as scoped measurements, and hoped-for user benefits as hypotheses until externally tested. Keep the baseline, hardware, quality rule and failure count beside performance claims. Do not turn a synthetic fixture, local multi-node demo or compilation check into a real-world deployment claim.

## Next validation priority

Test the evidence lifecycle with an independent research team and identify the minimum interface needed to connect its existing model runner.

## New workflow experiment

12/12 reported invalidation cases blocked governed predictions. All three unchanged controls remained available. Six revalidations restored serving. Historical audit: all three unreported data changes remained allowed until the node heartbeat reported the new version. Current local freshness checks now refuse serving-node changes before reporting; unreported other-node changes remain a limitation.

Synthetic engineering cases. [Protocol and complete outcomes](positioning-experiment.md). External adoption and time-saving claims still need external validation.

## Implemented core improvement (December 6, 2026)

See [onnx-models](onnx-models.md) for the shipped feature, real-data comparison, measured costs and explicit limits. Preserve the earlier synthetic audits as separate engineering evidence.

## Current core capability update

See [cross-node-freshness](cross-node-freshness.md) for the new opt-in capability, its executable matched comparison, negative controls and adoption limits. Earlier experiment records above remain historical evidence; they do not imply superiority over equivalently configured tools.
