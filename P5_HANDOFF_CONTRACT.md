# P5 Testing Agent handoff contract

P4 hands off a verified patch, its provenance, and proposed checks. The consumer is a future P5 Testing Agent. P4 itself performs replay, scope and Python syntax verification.

## Input envelope

Use the orchestrator's `result.coding` together with its `handoff`, `decision`, and `human_decision_status`. The demo JSON artifacts preserve this context. For planned work use the associated Planner result to check structural and required semantic validation. Retain the demo's `simulated` flag when presenting outcomes.

| Field | Meaning |
| --- | --- |
| `status`, `ready_for_p5` | A qualifying result has `patch_verified` and `ready_for_p5=true`. Blocked results carry no approved patch. |
| `patch`, `patch_sha256` | Exact UTF-8 unified Git diff, including checkout line endings in the hunks, and the digest of those bytes. The separate `.patch` file has the same bytes. |
| `source_fingerprint`, `source_files_sha256` | Scoped original identity. The fingerprint hashes the canonical map of repository-relative paths to original byte digests. These are not a full dependency or repository fingerprint. |
| `patched_fingerprint`, `patched_files_sha256` | Scoped identity after replay, over all files in the allowlist. |
| `handoff_fingerprint`, `developer_request`, `handoff_type` | Provenance for the exact adaptive scope and input. Retain the original handoff with the patch. |
| `affected_files`, `edits`, `repository_evidence` | Changed files and actions, added/removed lines, associated plan steps, exact replacements, and repository pointers. |
| `enterprise_constraints`, `policy_applicability`, `handoff.grounding.policy_evidence` | Applicable rule text and original sources. The handoff also retains the sourced applicability or exemption assessment. |
| `acceptance_criteria`, `required_checks` | Scoped task criteria and required checks. Planned steps may supply additional acceptance criteria. |
| `existing_tests`, `proposed_tests` | Existing and proposed checks from the plans. The fast path supplies required checks without requiring a separate test plan. |
| `scope_validation_passed`, `applied_in_isolation`, `patch_reproduced`, `syntax_validation_passed`, `syntax_checked_files` | Independent P4 verification outcomes. An empty Python-check list means Python syntax verification was inapplicable. |
| `behavioral_testing_status` | `pending`. P5 must record real behavioral outcomes before claiming correctness. |

## Future verification sequence

1. Verify the patch digest and require the scope, isolation, and replay flags. Verify applicable Python syntax results and decision/authorization provenance. Reject mock results as live evidence and reject unauthorized or escalated outcomes.
2. Select a disposable test workspace from a known repository revision. Verify scoped original byte hashes immediately before `git apply --check` and apply. Record the full revision, dependency and test environment separately from P4's scoped fingerprint. Recompute the patched file hashes and reject unexpected writes.
3. Resolve existing check names in a trusted test configuration. Model-suggested checks are proposals and should not be executed as arbitrary shell strings. Compile only where appropriate and run approved, isolated tests against the original and patched snapshots. Retain baseline failures, acceptance results, and regressions separately.
4. Add proposed acceptance tests under their own policy and file-scope checks. Return evidence for `test_failure`, `regression_failure`, or `failed_code_repair` whenever verification fails. Scope changes must return to adaptive assessment. Use bounded retries and escalate unresolved conflicts.

The contract authorizes an isolated patch handoff. Applying changes to the source repository, committing, merging, or deploying remains outside this interface.
