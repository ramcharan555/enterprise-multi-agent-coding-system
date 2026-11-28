# P6 human intervention and UI handoff contract

P6 consumes the adaptive request state plus P4 coding and P5 testing results. It should make authorization, verification and escalation visible. P5 does not create a human approval, apply a patch to the original repository, commit, merge or deploy.

| Input | Display and verification responsibilities |
| --- | --- |
| `developer_request`, `decision`, `human_decision_status`, `handoff` | Initial intent, selected path, exact scope, risk, authority state and policy. Preserve whether a human was required and any sourced resolution. |
| `handoff.grounding` and snapshot | Repository lines, policy text and source, assessed scope and original scoped byte digests. Distinguish missing evidence from sourced non-applicability. |
| `coding` and `testing.final_patch` | Show the initial and final exact diffs separately after repair. Verify the testing patch hash before presenting a validated artifact. Show scope, syntax and replay status separately from behavioral verification. |
| `testing.status` and `eligible_for_completion` | `passed` plus eligibility means the configured trusted checks completed. Display incomplete, failed, blocked or uncertain as unresolved and include observed evidence. |
| `baseline`, `patched`, `comparison` | Display selected and collected test IDs, outcomes, baseline failures, introduced failures, resolved failures, collection/skip changes and command/environment provenance. A skipped or timed-out run is not a pass. |
| `policy_verification`, `generated_tests` | Per-rule source and linked checks. Preserve `verified_by_check`, `reviewed_not_executable`, `not_verified`, `failed` or `uncertain` as distinct evidence. Proposal code remains separate from the implementation patch and is unexecuted in the current host mode. |
| `repair_history`, `model_call_counts`, `provider_calls` | Show test feedback, attempted revisions, patch identity transitions, timings and usage. Keep fixture and live provenance visible. Held-out details must not be included in a coding repair prompt. |
| `blocking_issues`, `failure_category`, `human_escalation_required` | Explain the exact blocker and the next targeted decision. If an adaptive condition blocked before coding, the testing result is absent and the original adaptive escalation remains authoritative. |

## Human actions and continuation

- Missing requirements or policies require sourced clarification through the adaptive resolution contract. Re-retrieve evidence and verify the new scope before coding.
- A stale snapshot, scope violation, or provenance mismatch returns to adaptive assessment. Do not approve an old patch against new bytes.
- A dependency, timeout, or isolation problem may require a trusted test profile or approved isolated backend. Record the profile and retry only within an explicit budget.
- A persistent baseline failure needs triage and remains distinct from a newly introduced regression. A held-out failure may be discussed without revealing its hidden assertions to the code generator.
- A known policy contradiction, missing required verification, or unauthorized risk remains blocked. A human resolution must identify its source and applicable request/snapshot. P6 must authenticate authorization before using it.

P6 can present a verified patch and report for routine eligible tasks without a mandatory approval prompt. A later action that applies changes to the original source or publishes them requires its own authority and is outside P5 and this handoff.
