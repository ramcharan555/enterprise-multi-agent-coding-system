# P7 readiness report

**Decision: PRE-EVALUATION HARDENING INCOMPLETE — BLOCKERS REMAIN (29 November 2026).**

The 30 Requests/Click rows in P7_DATASET_MANIFEST.md are candidate assignments, not a sealed benchmark. P7_EXPERIMENT_PROTOCOL.md specifies B1–B5 and comparable context, model, snapshot, verification and telemetry rules. No final held-out comparison was run. A separate draft package is at `evaluation/reviewer_package/`.

## Verified in this continuation

P4 controlled creation and structured scope expansion were tightened. The complete root suite passed **221 tests, 1 skipped**; the complete nested Agent 2 suite passed **128 tests**. Workflow API tests passed as part of the root suite (14 tests). Frontend tests (3), type checking and production build passed after Click routing. Docker isolation and cleanup probes were saved under `evaluation/`. The Click application path passed a synthetic-provider, real-Docker fail-before/pass-after smoke. A distinct live Gemma Click request produced a verified patch and completed baseline/patched Docker runs, but P5 correctly withheld completion when its acceptance proposal failed validation. Ambiguous case F correctly escalated without code execution.

## Readiness blockers

1. A–E live development pilots are not complete. Cases A and C–E conservatively escalated before code generation; B is incomplete after failed acceptance proposal validation. Genuine planning, creation, repair and successful live generated acceptance remain unproven. See `FINAL_DEVELOPMENT_PILOT_REPORT.md`.
2. The open-request assessor currently recognizes only exact, single-symbol editorial replacements. It does not ground novel combined, cross-file, creation or behavioral tasks sufficiently for autonomous handoff. A returned human-assisted decision is safe but does not satisfy the requested implementation pilots.
3. Chromium UI smoke was not completed. Frontend unit tests, type checking and build passed.
4. Docker cleanup after exceptions and ordinary failing tests, plus a fully hash-locked image build, remain unverified.
5. Independent historical snapshots, evaluator fixtures, labels, reference implementations and reviewer sign-off are not sealed. The benchmark harness has no demonstrated comparable B1–B5 end-to-end execution.
6. Eight pinned historical output JSON files are absent from the workspace, Git history and nearby backup; the user confirmed no originals are available. Production archive hash checks remain intact and missing availability is explicit in API/UI. The workflow API contract tests use separate labeled synthetic fixtures and pass. The archives were not recreated.

## Independent sealing procedure

An independent reviewer should freeze each candidate's exact task text, pre-fix source commit and file hashes, index and policy revisions, allowed write scope, expected route, reference behavior, independent tests and test hashes. Verify the development/held-out split for normalized task text, symbol overlap and upstream ancestry. Store evaluator code, labels and reference patches outside every indexed and model-visible root. Test that each oracle discriminates baseline and a reviewed reference implementation, then sign and hash an immutable manifest. Freeze Gemma model identifier, prompt/context caps, call and repair budgets, image ID, dependencies and run order before any held-out call. Audit that repair feedback cannot reveal private oracles. Only after reviewer sign-off should B1–B5 execute; record every blocked attempt in the denominator.
