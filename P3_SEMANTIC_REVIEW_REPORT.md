# P3 semantic plan review and bounded revision

**Date** 28 November 2026 · **Base** `4a80a594f090d10be9d612fa2945318db2044e31` plus existing uncommitted project work · **Model** `@cf/google/gemma-4-26b-a4b-it`

## Architecture and approval

The optional P3 path gathers repository evidence and original enterprise rules, validates the current ChangePlan structurally, and asks the configured model for a separate semantic review. A `revise` verdict sends the findings, the previous plan, and the original evidence back to the Planner. Every revised draft is structurally validated again before it can reach the reviewer. The deterministic validator and `ChangePlan` schema remain in use. Existing callers can still use structural-only planning and repository Q&A.

The workflow allows at most three new generation attempts and three review calls. A supplied baseline is checked against the current retrieved evidence and consumes no generation attempt. When earlier human findings reject the baseline, that draft and any exact copy must be revised before the reviewer can assess it. An actionable review may lead to a new plan while both budgets permit. Reviewer uncertainty, malformed output, provider failure, or exhausted review capacity stops further calls. Cloudflare call records identify the phase and invocation number and include the available latency and usage. In reviewed results, `valid` and `structural_valid` describe structural validity, `semantic_review_verdict` records the review outcome, and `eligible_for_human_approval` requires both checks to pass. `human_approval_status` stays `pending`, and `ready_for_p4` stays false. This workflow has no approval action.

### Reviewer contract

| Field | Meaning |
| --- | --- |
| `verdict` | Overall `pass`, `revise`, or `uncertain`. |
| `assessments` | Exactly one entry per constraint ID. Each entry has `verdict` (`met`, `unmet`, or `uncertain`), `assessment`, relevant `step_ids`, and `evidence` listing exact repository pointers or the original policy source. |
| `contradictions`, `missing_requirements` | Conflicting proposed behavior and omitted obligations. |
| `revision_feedback`, `blocking_issues`, `unresolved_questions` | Actionable changes, implementation blockers, and decisions still open. |

The reviewer checks constraint fulfillment, consistency, preserved behavior, appropriate files and symbols, feasibility, measurable acceptance criteria, tests, and scope. The adapter checks returned identifiers and citations against the input and disallows an internally inconsistent pass. It treats unverifiable or malformed responses as uncertain. A model judgment is advisory and cannot substitute for human review or for tests of an implementation.

## Files changed

| File | Change |
| --- | --- |
| `app/agents/plan_reviewer.py` | Reviewer schema, prompt, and consistency checks. |
| `app/agents/planner.py`, `app/agents/orchestrator.py` | Opt-in review, baseline input, bounded revision, history and Phase 4 gating. |
| `scripts/demo_planner.py` | Strict reviewed mode, separate output, review display and portable source references. |
| `tests/test_plan_reviewer.py` | Mocked semantic review, revision, and approval regression cases. |
| `demo-corpus/redirect-review-feedback.md` | The earlier human findings supplied as input for this task. The file is outside the ingested `demo-corpus/redirect` directory. |
| `.gitignore`, `README.md` | Artifact ignore rule and usage. |

## Strict live invocation

The run used the existing 716 aligned Requests chunks and vectors, the existing redirect corpus, the original developer request, and the same repository hints. `P3_LIVE_OUTPUT.json` was used as the baseline. Earlier human findings were supplied as review input. Credentials loaded locally without being printed.

```powershell
$env:MODEL = 'cloudflare:@cf/google/gemma-4-26b-a4b-it'
$env:KNOWLEDGE_CORPUS_DIR = 'demo-corpus/redirect'
$request = "CHANGE_REQUEST: Modify HTTP redirect handling to prevent HTTPS-to-HTTP downgrade redirects while complying with the project's redirect security policy."
$hints = 'Session resolve_redirects test_auth_is_stripped_on_http_downgrade test_should_strip_auth_http_downgrade test_manual_redirect_with_partial_body_read'
.\.venv\Scripts\python.exe scripts/demo_planner.py --live --review --review-budget 2 --baseline P3_LIVE_OUTPUT.json `
    --review-feedback demo-corpus/redirect-review-feedback.md --request $request `
    --repository-hints $hints --output P3_REVIEWED_LIVE_OUTPUT.json
```

### Baseline false positive

The first live review revalidated the original plan and issued `pass` after one review call and zero generation calls. Its `C1` assessment explicitly described retaining the prohibited sendable request in `_next` as compliant. It also credited verification and compatibility details absent from the draft. This conflicts with the original policy and prior manual findings. The genuine false-positive response is preserved in [P3_REVIEW_BASELINE_ASSESSMENT.json](P3_REVIEW_BASELINE_ASSESSMENT.json). It took **11,196.6 ms** and used **7,310 input + 610 output = 7,920 tokens**. Human approval stayed pending throughout.

I added the human-rejected-baseline gate before the single corrective run. The corrective invocation limits reviews to two so the initial evaluation and corrective run together use at most three review calls. The separate limit of three new generation attempts still applies. This gate prevents automatic acceptance of the unchanged, human-rejected plan. It cannot establish that a modified draft resolves the findings.

### Corrective live result

The corrective run sent one generation request and one review request. It exited `1` and saved both the original and revised ChangePlans, their structural checks, final review status, and the supplied human feedback in [P3_REVIEWED_LIVE_OUTPUT.json](P3_REVIEWED_LIVE_OUTPUT.json). Both drafts passed the deterministic validator. The reviewer cited a step or source outside the supplied evidence. The workflow rejected that review and recorded `uncertain`. The corrective artifact therefore contains no accepted machine per-constraint assessments for its revised draft. The archived first run contains the genuine per-constraint false-positive findings for the baseline. I stopped after the uncertainty rather than rerunning for a pass.

| Live provider call | Latency (ms) | Input tokens | Output tokens | Total tokens |
| --- | ---: | ---: | ---: | ---: |
| Initial baseline review | 11,196.6 | 7,310 | 610 | 7,920 |
| Corrective draft generation | 35,640.4 | 7,980 | 1,776 | 9,756 |
| Corrective draft review | 9,411.3 | 7,397 | 852 | 8,249 |
| **Total** | **56,248.3** | **22,687** | **3,238** | **25,925** |

The saved corrective status is `valid=true`, `structural_valid=true`, `semantic_review_verdict=uncertain`, `eligible_for_human_approval=false`, `human_approval_status=pending`, and `ready_for_p4=false`. I independently revalidated the revised plan and checked that all 12 saved repository pointers match the current Requests source. All three retained rules match `demo-corpus/redirect/redirect-security-policy.md` verbatim. They are `C1` for `RS-1`, `C2` for `RS-3`, and `C3` for `RS-2`. The baseline file retained SHA-256 `1d2008292f798e252fe58f9f9f50eb8da6a327c9f09dcef259354c6ea49abe82`. Both new JSON artifacts were checked for the absence of the configured credential values.

## Independent review of the revised draft

| Policy rule | Finding |
| --- | --- |
| `RS-1` Block before dispatch or exposure | **Unmet.** Step 1 checks each resolved hop before `self.send()` and requires a message without full sensitive URLs. Step 2 contradicts its own description by requiring `_next` to hold the `PreparedRequest` for the blocked HTTP URL. `Session.send` populates `_next` through `yield_requests=True` at `src/requests/sessions.py:820–821`, so that request could still be sent later. The failure type and credential-safe message remain open. |
| `RS-2` Preserve allowed redirects and authentication | **Incomplete.** The plan lists all three allowed scheme transitions and keeps `test_should_strip_auth_http_downgrade` in the regression set. It does not require explicit relative and scheme-relative tests or specify how the original response is returned without an unsafe next action. The no-follow test still expects exposure. It should also name the unrelated auth retention regression and clearly preserve helper behavior. |
| `RS-3` Prove zero dispatches deterministically | **Incomplete.** The revised criteria now require deterministic proof of no HTTP request and reconciliation of the old downgrade integration test. The plan does not specify transport instrumentation or the required `HTTP → HTTPS → HTTP` case. Its named regression list includes redirect limits and method/body behavior but omits the explicit history no-self-reference and unrelated auth retention tests. |

The substantive blocker is unchanged despite the structural pass. No Requests files or index artifacts were edited during this task, and no proposed patch or tests were executed against the vendored library.

## Automated verification and readiness

- **64 targeted tests passed** across semantic review, Cloudflare, Planner, router and orchestrator. Mocked cases cover policy violations despite structural validity, contradictory steps, reviewer-guided revision, uncertainty, malformed output, provider failure, evidence integrity, bounded calls, and approval gating.
- **129 root tests passed** in 78.26 seconds with cached CodeT5+. `git diff --check` and the vendored-source change check passed.

**P3 INCOMPLETE — BLOCKERS REMAIN.** The mechanism is implemented and demonstrated against real evidence. The revised live draft still contradicts the policy, and its reviewer result was unverifiable. P4 remains gated on a corrected proposal, an evidence-valid review, and explicit human approval. Same-model assessment can produce confident false positives, and exact evidence validation cannot detect every incorrect interpretation.
