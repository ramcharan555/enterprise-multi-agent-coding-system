# P4 Coding Agent handoff contract

P3.5 emits a scoped proposal for a future Coding Agent. Both inputs use the same envelope. P4 should consume the envelope only after validating `ready_for_coding`, freshness, scope, and any required human decision supplied by a trusted caller. Neither type implies that a patch exists or that tests passed.

| Envelope field | Meaning |
| --- | --- |
| `stage` | `coding`. P3.5 hands off to this future stage. |
| `kind`, `input` | `change_specification` with a `ChangeSpecification`, or `change_plan` with a validated `ChangePlan`. |
| `scope`, `allowed_target_files` | Exact assessed change description and existing, repository-relative paths. The planned variant must cite evidence for every affected path. Future support for new paths requires an explicit scope decision. |
| `acceptance_criteria`, `required_checks` | The assessment-level success criteria and required validation. A planned input also contains step criteria and proposed tests. |
| `grounding.repository_snapshot` | Absolute target directory, SHA-256 of each scoped file, and deterministic digest of their canonical hash map. The current identity is scoped. A downstream implementation should also bind its isolated workspace to a repository revision and record dependency state where relevant. |
| `grounding.repository_evidence` | Real retrieved `path:Lstart-end` pointers matched against current file contents. |
| `grounding.policy_evidence`, `policy_status`, `policy_scope_reason` | Original rules and source paths, with applicable or explicitly verified non-applicable status. A scoped exemption is preserved as evidence even if there are no applicable rules. |
| `workspace_mode` | `isolated_patch_only`. Future execution prepares a patch under the existing human and policy boundary. |

The fast specification provides the original request, intended scope, allowed files, evidence, applicable constraints, criteria, validation checks, low risk, and scoped snapshot. It does not require a plan graph. The full plan provides exact affected-file pointers, constraint-linked steps, dependencies, per-step criteria, risks, and tests. P4 should honor both its planned file subset and the outer allowed scope. Outer task criteria and source provenance apply to both types.

## Gates and downstream behavior

1. Validate the result and source provenance. For a planned handoff, require deterministic validity and a passing semantic review when `semantic_review_required` is true. An unresolved recorded objection or missing evidence blocks execution. The reviewed result should remain available for inspection.
2. Prepare an isolated writable workspace and recompute scoped hashes before edits. Enforce repository containment and file allowlists at read/write boundaries, including symlink and path alias checks. If evidence changed, return to retrieval and assessment. A request to expand scope returns to P3.5 for reassessment and any required authorization.
3. An autonomous handoff requires `autonomous_execution_allowed=true`. An authorization-gated result requires an explicit trusted human record tied to the request, assessed scope, policy evidence and snapshot. `human_decision_status=authorized` permits an authorized handoff and does not grant general autonomous permission. P3.5 has no identity or signature service, so a future caller must authenticate human decisions. Do not treat arbitrary JSON as verified authority.
4. Produce a patch plus changed-path manifest, evidence and constraint mapping, fingerprint, and proposed validation commands. No commit, merge, deployment or production mutation is authorized by this contract.
5. A future P5 receives the patch, original snapshot and evidence, requirements, affected files, and expected acceptance behaviors. It should run relevant checks in isolation, preserve baseline failures separately, and record commands and outcomes.

## Prospective transition events

The tables below describe future consumers. P3.5 emits the initial handoff and escalation only.

| Future event | Evidence to retain | Transition |
| --- | --- | --- |
| `coding_failure` | Error, affected step, attempted edits, workspace state | Bounded retry for recoverable failure or a targeted request for developer input. |
| `scope_violation` | Attempted path, allowlist, and patch manifest | Stop the write. Reassess scope and authorization. |
| `test_failure` | Command, output, and unmet acceptance criterion | Bounded repair, then rerun the failing check and regressions. |
| `regression_failure` | Baseline and patched results plus affected behavior | Escalate if causation or the proposed correction is unclear. |
| `failed_code_repair` | Repair history, patch revisions and verification evidence | Human-assisted path when the budget expires. |

Future event payloads should include the request, stage, snapshot ID, blocker code, provenance, attempt count, prior outputs and proposed continuation action. P3.5's `HumanResolution` records the source and scope of a human correction. Resuming requires fresh checks. The future Coding and Testing stages still require implementation and evaluation.
