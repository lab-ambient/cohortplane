# Competitive landscape

Reviewed December 4, 2026. This is a documentation comparison, not a performance benchmark.

## Current conclusion

Cohortplane is an early, focused research control plane. It does not currently outperform the established federated learning ecosystem overall. Its implemented runtime supports bounded binary logistic regression over numeric tables. No full-runtime cross-framework performance benchmark has been run. A [paired method and equivalent-policy comparison](fair-comparison.md) now executes official Flower FedAvg/FedAdam and MLflow validation. Matched FedAvg outputs and equivalent policy decisions agree; no overall platform superiority is established.

| Platform | Documented scope | Implication for Cohortplane |
| --- | --- | --- |
| [Flower](https://flower.ai/docs/framework/) | Multiple ML backends; federation strategies; simulation and deployment; documented DP, secure aggregation, OIDC and audit logging | Model breadth and privacy/deployment features are materially broader. Data locality, SDKs and auditability are not unique to us. |
| [NVIDIA FLARE](https://nvflare.readthedocs.io/en/main/run_mode.html) | Simulator, POC and production modes, provisioning, dashboard and distributed deployment options | A dashboard is not a novel differentiator. We need evidence of an easier specific workflow. |
| [OpenFL](https://openfl.readthedocs.io/en/latest/) | Backend plugins including PyTorch and TensorFlow; federated evaluation; documented secure aggregation, verifiable datasets and analytics | Broader model support and established federation mechanisms. Dataset provenance is not exclusively ours. |

Documentation lists capabilities, not independent certification of security, usability or performance. Configuration, feature maturity and threat models must be checked before adoption.

See the [code-level architectural review](architectural-position.md) for the evidence-to-serving integration, snapshot semantics, measured lookup optimization and explicit limitations. Flower’s documented audit logging is an Enterprise feature; our local Apache-2.0-licensed audit log is not equivalent enterprise audit functionality.

## What exists in Cohortplane

- One console follows nodes, dataset versions, runs, round jobs, immutable model ancestry, evaluations and deployments.
- Outbound nodes enforce local capability/output policy; signed bounded tasks avoid arbitrary remote code execution.
- Python and TypeScript SDKs, CLI, HTTP API and optional MCP bridge share a project-scoped control plane.
- Self-hosted Docker network supports reproducible experiments and node-local authenticated inference.

These are implemented product characteristics, not proven competitive wins. A deliberately narrow kernel reduces scope and flexibility; it is a tradeoff, not evidence of superior security.

## Differentiation to validate

Our opportunity is a domain-neutral operations layer connecting definitions, data provenance, evaluation and model deployment. Versioned definitions, applicability scopes and runtime evidence gates are implemented. Equivalent rules can also be assembled with external tools; lower operating effort has not been measured. Integrating Flower or FLARE as execution engines could avoid rebuilding mature training infrastructure. These adapters are proposed, not shipped.

Missing production capabilities include general model runtimes, secure aggregation/differential privacy, enterprise SSO, high availability, broad hardware scheduling and external multi-organization validation. Local data residency does not rule out model leakage or establish compliance.

## Fair benchmark plan

1. Freeze each platform version and publish configuration, environment and dependency locks.
2. Use identical model math, initialization, optimizer, learning rate, local steps, aggregation weighting, data preprocessing and held-out splits. Audit cross-framework equivalence before timing.
3. Start with 2, 5 and 20 nodes on the same hardware/network constraints. Include IID and non-IID partitions; do not relabel simulated partitions as independent hospitals.
4. Record setup time and successful task completion in user studies; measure wall-clock time, bytes transferred, peak memory and coordinator load separately from accuracy, log loss and Brier score.
5. Exercise node loss, delayed clients, duplicate submissions, cancellation, restart and revoked access. Report failures, not only successful runs.
6. Use multiple seeds and repeated trials; publish raw results, confidence intervals and unsupported configurations. Privacy settings must be equivalent or comparisons must be separated.
7. Compare the complete task (register nodes → train → evaluate → inspect → deploy), not screenshots or repository popularity.

The WDBC demonstration measures one model on 163 held-out records from a single public dataset split across simulated sites. Its 39.9% baseline and 84.0% trained accuracy do not establish superiority over any platform, general health accuracy or clinical utility. See [the actual protocol](public-data.md).
