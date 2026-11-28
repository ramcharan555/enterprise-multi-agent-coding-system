# P4 Coding Agent — isolated scoped patches

**Date** 28 November 2026 · **Outer project base** `4a80a594f090d10be9d612fa2945318db2044e31` plus existing uncommitted work · **Vendored target** `repositories/requests`

## Implementation and boundaries

`AgentOrchestrator.run()` accepts `coding_agent=CodingAgent(...)` on the existing opt-in adaptive path. A fresh `AdaptiveWorkflow` result is produced in process. No serialized plan upload or caller readiness flag can invoke the coding entry point. An escalated workflow has `coding=null`. Repository Q&A, standalone planning and adaptive handoff preparation retain their previous entry points.

P4 rechecks that the workflow is eligible, the policy and repository evidence are present, and file scope matches the assessment and snapshot. It rereads bytes and verifies all scoped source hashes before any coding model call and again before returning a patch. It validates exact citation ranges against the captured source. A fast specification is compared to the scope envelope. Full plans are parsed and structurally rechecked against the captured files, names, citations and constraints. Required semantic review must have passed in the fresh workflow. P4 accepts autonomous low- and medium-risk handoffs. Authorized high-risk execution remains blocked at the P4 boundary until there is an authenticated authorization mechanism for its caller.

The model receives the request, scoped source and evidence, constraints, acceptance checks, and applicable steps. It returns `EditProposal` JSON. Each `TextEdit` has an exact path, expected old span, replacement span and, for planned work, a step ID. The edit is valid only when the old span occurs exactly once. File creation, deletion, renaming and command fields are outside the edit schema. Planned edits are applied in topological step order and each file must belong to its referenced step. A proposal can request scope expansion or return a fast task for reassessment and planning. These actions do not apply edits. Invalid output, exact-source mismatches, scope violations, syntax failures and replay errors may receive bounded feedback. Maximum generation attempts is three.

## Workspace, scope, and patch verification

Git reported that `repositories/requests` belongs to the outer repository. Its tracked tree at the base revision is `fba2e58c499e2e54f6dcf82c52df27201c2affee`, so a separate worktree of the outer project would copy unrelated content. P4 materializes two temporary, allowlisted snapshots with original byte content. It writes exact replacements only to the first copy. It always cleans both copies through `TemporaryDirectory`, retaining only the output patch and metadata. No `.env`, credentials or outer application files are copied into either snapshot.

Paths must exactly match an allowed canonical spelling. Dot/parent paths, drive-qualified and UNC paths, Windows device names, noncanonical aliases, sensitive paths and reparse points are rejected. Each scope entry must resolve inside the trusted root as a regular existing file. Directory and file inventories are inspected independently after edits. The edited bytes must equal the intended output. Python files are compiled for syntax without execution. Editorial Python changes also compare ASTs with docstring text normalized, which catches changes to executable syntax in the editorial path. Source and model output are checked against configured Cloudflare credentials, and Git subprocesses receive a restricted environment.

The patch is a UTF-8 unified Git diff with `a/` and `b/` paths and checkout line-ending preservation. Git runs `apply --no-index --check` and `apply --no-index` against the second snapshot. A full inventory and hash comparison must reproduce the edited bytes. The affected-file manifest records added and removed lines, actions, step IDs, repository evidence and original policy references. The result distinguishes successful application, scope validation, byte-identical replay, syntax coverage, and pending behavioral tests.

## File and interface summary

| File | Purpose |
| --- | --- |
| `app/agents/workspace.py` | Safe paths, snapshot copying, whole-workspace inspection, diff creation, Git replay. |
| `app/agents/coding_agent.py` | Handoff boundary checks, typed edits/results, dependency ordering, bounded recovery, and P5 readiness. |
| `app/agents/orchestrator.py` | Opt-in coding integration after adaptive assessment. |
| `scripts/demo_coding_agent.py` | Live A, simulated B and D, archived blocker C, and non-overwriting artifact writer. |
| `tests/test_coding_agent.py` | Deterministic coding, scope, workspace, replay, recovery and authorization tests. |
| `P5_HANDOFF_CONTRACT.md`, `README.md`, `.gitignore` | Downstream contract, command examples, and local artifact rules. |

## Actual demonstrations

| Case | Result |
| --- | --- |
| A · Fast-path docstring | The real Project policy and Requests evidence selected a one-file fast handoff. Zero Planner calls, no mandatory human approval, and one real Cloudflare Gemma 4 generation. The patch changes only “Verify a SSL certificate” to “Verify an SSL certificate” in `src/requests/adapters.py`. Scope, syntax, isolated application and replay all passed. |
| B · Planned decoding aliases | Real repository and policy retrieval, with explicitly simulated Planner, reviewer and coding completions. One Planner generation, one review and one coding attempt produced a structurally checked two-file patch. `src/requests/models.py` and `src/requests/utils.py` both replayed, compiled and remained tied to `S1`. This is an interface demonstration with no live planned-path semantic or behavioral validation. |
| C · Archived redirect contradiction | Human-assisted, preserving the `_next` blocker and authorization requirement. Zero Planner or coding calls and no patch. |
| D · Unauthorized file | One simulated attempt proposed touching `src/requests/utils.py` outside the fast-path adapter allowlist. P4 refused the edit, returned a scope-expansion request, and produced no patch. |

The A provider call ended with `finish_reason=stop` after **8,497.1 ms**. Cloudflare reported **8,250 input + 321 output = 8,571 tokens**. B–D had no remote model usage.

| Artifact | SHA-256 of patch |
| --- | --- |
| [Live fast output](P4_FAST_PATH_OUTPUT.json) · [patch](P4_FAST_PATH.patch) | `1799414256ed1c2afcd86b8e614ea12575a6b76b98d8f55b54fbe265b71b7ed5` |
| [Simulated planned output](P4_PLANNED_PATH_OUTPUT.json) · [patch](P4_PLANNED_PATH.patch) | `c29364c2a92b03f85a01e0ad8032bdde776e415a3ce3d22f48c406f805e7fe47` |

Both saved patches reproduced their recorded patched-file digests when I independently replayed them against additional clean copies. I also checked the artifacts for absence of the configured token and account ID. The vendored-source Git diff remained empty, and the earlier P3 live and reviewed files retained their SHA-256 values. The Requests index was not rebuilt. The added replan signal and result redaction were regression-tested after the live demo. The recorded live patch was independently verified and was not regenerated using another paid call.

## Automated verification

- **111 targeted tests passed, one skipped** across Coding Agent, adaptive workflow, reviewer, Cloudflare, Planner, router, and orchestrator.
- **176 root tests passed, one skipped** in 70.68 seconds with cached CodeT5+. The native Windows symlink test skipped because this process could not create the link. The separate simulated Windows reparse-attribute check passed.
- The targeted suite exercised exact and stale source preconditions, planned dependency order, workspace isolation, unauthorized paths and case aliases, forbidden edit actions, syntax and editorial guards, bounded repairs, scope reassessment, credential redaction, and clean replay.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pytest -q -p no:cacheprovider tests/test_coding_agent.py tests/test_adaptive_workflow.py tests/test_plan_reviewer.py tests/test_cloudflare.py tests/test_planner.py tests/test_router.py tests/test_orchestrator.py
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& $py -m pytest -q -p no:cacheprovider
```

## Limitations and readiness

- The temporary-copy boundary isolates filesystem writes for this workflow. It is not an OS security sandbox. Patch generation does not run target code or arbitrary commands.
- The workspace snapshots only scoped files. Full-environment behavioral tests, test-driven repair and verification of policy behavior belong to P5.
- The edit protocol currently supports existing, plain UTF-8 files with uniform LF or CRLF endings and a conservative path subset. Scope expansion needs fresh adaptive assessment. High-risk execution remains blocked pending a trusted authorization integration.
- B establishes planned handoff compatibility with simulated completions. The live redirect case remains blocked. Neither case establishes behavioral correctness.

**P4 COMPLETE — READY FOR P5.** The live eligible fast path produced one scoped, syntax-checked and independently reproduced patch. The testing handoff carries its exact bytes, source and patched digests, policy evidence and acceptance criteria. Behavioral verification is pending.
