# Execution notes

The first invocation reached a successful production node evaluation but the supplementary direct-runner comparison passed an unnormalized specification without its default `positive_class_index`. The internal runner rejected it. The harness now uses `parse_model(...).model_dump()`, as production routes already do. No model, split, threshold or acceptance criterion changed. No complete results file existed from that interrupted invocation.
