# P7 experiment protocol

**Status** Development and benchmark preparation. Final comparisons remain locked pending a frozen reference set and approved isolated verification.

## Comparable configurations

| ID | System | Model-visible context and stages |
| --- | --- | --- |
| B1 | Direct Gemma 4 | Fixed basic source context published per benchmark task, capped before execution. |
| B2 | Repository RAG | Same request and context cap with the versioned repository retriever. |
| B3 | Repository and enterprise RAG | B2 plus scoped policy retrieval with sourced requirements and the same aggregate context cap. |
| B4 | Fixed workflow | B3 with mandatory planning for all eligible implementation tasks. |
| B5 | Adaptive workflow | Same retrieval and generation environment, with the adaptive fast, planned and escalation paths. |

Use the same Cloudflare Gemma 4 identifier, request, source digest, policy revisions, output schema, call ceiling and executable oracle per task. Document the actual API model identifier because model weights cannot be independently pinned at the provider. Keep persistent transport and model settings fixed; counterbalance run order and record unavailable telemetry as null. A blocked attempt stays in the denominator and is reported by blocker category. Do not substitute a mock for provider failures.

The prospective arms and limits are also recorded in `evaluation/p7_configurations.json`. This configuration is a protocol artifact. An end-to-end comparative runner remains pending independent verification.

## Split, authorization and leakage controls

Development cases are in `evaluation/development_pilot.json`. They can be used for retrieval calibration. The held-out quota is 30 prospective cases across the categories in the [dataset manifest](P7_DATASET_MANIFEST.md). Freeze and hash independent expected outcomes, policy versions, and isolated evaluator fixtures before any held-out model request. Store evaluator code, answer patches, private oracles and historical fixed state outside indexed source roots. Do not accept the same task from the development and held-out sets. A second reviewer should inspect corpus membership and identical normalized task text, symbol overlap and upstream commit ancestry before sealing the split.

Prevent holdout feedback from reaching model or repair agents. They may see a disclosed regression set with actionable results. Independent evaluator tests run after generation and repair. Report a separate missing-check outcome when a profile or isolated runner cannot execute. Do not weaken original test assertions.

## Outcomes and ablations

- Repository and policy retrieval use macro per-task precision and recall at a frozen k. Record relevant retrieved evidence and applicable policy decisions separately. For labeled irrelevant or absent-policy queries, report abstention and false attachment.
- Validate ChangePlan schema and grounding before human rubric scoring for scope, dependency order, policy completeness and substantive correctness. Score policy adherence against source requirements and executable evidence where practical. Measure adaptive route and escalation decisions separately from plan correctness.
- Verified task resolution requires all independent fail-to-pass and pass-to-pass checks for the approved snapshot. Count introduced and pre-existing failures separately. Record environment errors, skips, timeouts, incomplete scope and only the observed retry budget. Patch similarity is descriptive only.
- Run repository-only lexical, vector and hybrid ablations on the same inputs and frozen k. Run policy lexical, semantic and hybrid retrieval independently. Compare disabled repair against bounded repair from the same initial patch and disclosed regression findings.
- Record retrieval time, model calls, input/output tokens, latency and end-to-end duration. Report per-configuration strata and paired task results. With a small set, report counts and uncertainty intervals separately from the mean. Keep live, simulated, replayed, incomplete, blocked and failed statuses distinct.

## Research rationale

AST evidence and scoped localization follow the direction of AutoCodeRover. Separate localization, repair and validation reflect Agentless. The interface limits exposed repository operations, informed by SWE-agent. [AutoCodeRover](https://arxiv.org/abs/2404.05427) · [Agentless](https://arxiv.org/abs/2407.01489) · [SWE-agent](https://arxiv.org/abs/2405.15793)

Separate evidence and generation errors following the design guidance of RAGChecker. Measure when adaptive routing changes the execution cost and outcome rather than extrapolating from question-answering workloads. [RAGChecker](https://arxiv.org/abs/2408.08067) · [Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389/)

Use executable behavioral criteria and discriminate baseline and patched behavior. Validate test proposals independently before crediting coverage. [SWE-bench](https://arxiv.org/abs/2310.06770) · [TestGen-LLM](https://arxiv.org/abs/2402.09171)
