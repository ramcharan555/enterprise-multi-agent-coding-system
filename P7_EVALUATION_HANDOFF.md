# P7 research evaluation handoff

P7 can evaluate the original question of whether repository and enterprise grounding improves the usefulness and correctness of adaptive coding workflows. Keep stage-specific measures separate from end-to-end verified task outcomes.

| Evidence | Available material | What it supports |
| --- | --- | --- |
| Mid-evaluation integration | Original presentation and `PROJECT_HANDOVER.md` | The reported 180 routing and execution cases and 83 tests describe the historical academic baseline. The original 180-case inputs were unavailable during handover. |
| Current P1 Q&A | `evaluation/dataset.py`, `evaluation/runner.py` and the recorded 80-case run | Measures repository context and cited answer plumbing. The earlier default Q&A answerer was mocked. |
| Adaptive decisions | `evaluation/adaptive_cases.json`, `evaluation/adaptive.py`, P3.5 report | Author-labeled tasks for preliminary decision analysis. |
| Plans and reviews | Preserved P3 outputs and semantic review reports | Structural and manual checks, including the unresolved redirect contradiction. There is no historical-change Planner benchmark yet. |
| Patch and behavioral verification | P4 and P5 reports and saved A–F results | Live fast-path and behavioral examples, fixture-based conditional planning and repair, baseline failure attribution and safety-gate observations. |
| P6 integration | `P6_LIVE_EDITORIAL_OUTPUT.json`, archive replays, and terminal `/artifacts/report` exports | Actual phase events, planner and coding counts, original and patched outcomes, failure attribution, artifact identity and model metadata when observed. SQLite retains records and event order. |

Use the report JSON as a per-run export. Keep live, archive and simulated stages explicitly labeled. The archives preserve original model and test provenance. The mutable SQLite database supports the local UI and should be paired with immutable exported artifacts for experiments. Record missing token, latency and invocation metrics as missing.

Candidate P7 questions include whether grounded retrieval improves plan and patch quality, how many Planner calls the fast path saves, whether semantic review finds policy contradictions, and how often P5 detects regressions or successful repairs. A held-out historical or authored task set should define policy links, patch scope, fail-to-pass tests and regression tests before running the comparisons. Report coverage, refusals, escalation quality, resource use, model variability, and unsupported-isolation cases separately. Plan quality and code correctness require their own reference criteria.

The current suite covers a pinned Requests snapshot and project-authored policies. Historical fixture results and the live P6 docstring correction are small demonstrations. Generalization to unseen repositories, real enterprise documents, and arbitrary model-generated tests remains open. No large-scale P7 experiment was run during P6.
