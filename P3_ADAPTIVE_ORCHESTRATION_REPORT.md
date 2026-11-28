# P3.5 adaptive orchestration and conditional handoffs

**Date** 28 November 2026 · **Base** `4a80a594f090d10be9d612fa2945318db2044e31` plus the existing uncommitted P1–P3 implementation and experiment artifacts.

## Architecture

P3 previously sent explicit change requests through the Planner and, in reviewed mode, always kept human approval pending. Its live redirect demonstration exposed a limit of structural and model review: a grounded plan could still describe an unsafe next request, and a model reviewer could miss the contradiction.

The adaptive design principle is **AI understands → AI plans when necessary → AI implements → AI validates → AI escalates when necessary**. P3.5 implements the read-only portion through a contract for future coding. Repository Q&A and explicit structural or reviewed planning retain their existing entry points. `AgentOrchestrator.run(..., adaptive=TaskAssessment(...))` opts into the new workflow for coding and change-request intents. Explicit plan wording bypasses fast routing whenever the adaptive request has sufficient evidence and authorization. The separate legacy plan-only entry point remains available.

```mermaid
flowchart TD
    A[Request and scoped assessment] --> B[Repository and policy retrieval]
    B --> C{Evidence and policy checks}
    C -->|Recoverable evidence gap| B
    C -->|Missing, conflicted or unauthorized| E[Human-assisted escalation]
    C -->|Grounded| D{Scope, dependencies, complexity and risk}
    D -->|Local, low risk| F[Lightweight change specification]
    D -->|Complex or explicit plan| P[Existing Planner and structural validator]
    P --> R[Semantic review where required]
    R -->|Repairable finding within budget| P
    R -->|Unresolved or uncertain| E
    R -->|Checks pass| H[Scoped handoff to future Coding Agent]
    F --> H
    E -->|Sourced correction and fresh checks| B
```

## Decision and evidence rules

| Signal | Implemented assessment |
| --- | --- |
| Complexity | Uses a sourced task kind, assessed target scope, local versus cross-file dependencies, architecture and public interface changes, and targeted versus integration testing. The file-count threshold applies only once the request is classified as local. Unknown complexity takes the planned path where grounding and risk are established. |
| Risk | Combines declared risk, specific sensitive/destructive flags, and conservative text signals that can increase the risk. Text does not permit a fast handoff. Unknown risk, ambiguity and unresolved assumptions escalate. High risk and configured medium risk gates require explicit authorization. |
| Repository evidence | Every scoped path must have at least one exact retrieved `path:Lstart-end` excerpt whose text matches the current repository source. The workflow rejects outside-root or noncanonical paths and records file-content hashes. |
| Enterprise evidence | Requires a scoped applicability decision, named source, and relevant markers retrieved from that source. No returned rule means unknown applicability. Verified non-applicability requires an explicit exemption or scope exclusion from the named source. Conflicting assessments, or differing retrieved texts with the same scoped marker, block progression. |
| Known rejection | Recorded human findings are carried into escalation and cannot be cleared by a positive model verdict. A sourced human correction must identify the finding being resolved. Corrected policy or plan cases are reassessed and require review. |

`AdaptiveDecision` records the initial assessment, final path, risks, complexity, reasons, missing evidence, blockers, and next action. The outer result separates structural and semantic status, human decision status, provenance, and `ready_for_coding`. Default policy allows one assessed fast-path file, at most two retrieval attempts, three plan generations, and two reviews. `DecisionPolicy` configures these within fixed ceilings. The initial heuristics are provisional. The workflow does not manufacture confidence scores.

## Transitions and human intervention

- **Fast.** A localized, low-risk task with checked evidence and criteria produces a `ChangeSpecification` and never invokes the Planner. A new cross-file dependency, interface change, or broader testing requirement can be reassessed as planned.
- **Planned.** The existing Planner performs bounded structural repair and optional semantic revision. P3.5 independently rechecks the returned plan against the scoped files and exact pointers. Required semantic review must pass. The legacy reviewer's human approval flag is separate from adaptive readiness. Eligible scoped handoffs need no mandatory human approval.
- **Human-assisted.** Missing evidence gets a bounded retrieval pass with scoped hints. Policy conflicts, unresolved requirements or historical contradictions, uncertain required review, invalid plans or scope violations, and authorization gaps stop handoff. No identical-evidence retry is forced after an uncertain review. New evidence or a human correction can be recorded and reassessed.
- **Authorization and resumption.** `AdaptiveWorkflow.resume()` accepts a `HumanResolution` with action, source, notes and the specific issue it resolves. Authorization is bound to the unchanged request, scoped file hashes, assessment, and policy evidence. It never turns a high-risk handoff into an autonomous one. Changed scope or evidence requires reassessment. Escalation records stage, reason, evidence, history, previous outputs, required developer input, and available actions. The Python caller is responsible for authenticating human decisions.

Future coding, scope, testing, regression and code-repair events are defined as downstream contracts in [P4_HANDOFF_CONTRACT.md](P4_HANDOFF_CONTRACT.md). This milestone does not modify the target, run a proposed patch, commit, merge or deploy.

## Files changed

| File | Purpose |
| --- | --- |
| `app/agents/decision_engine.py` | Typed task assessment, configurable policy, blockers, decision fields and deterministic route rules. |
| `app/agents/adaptive_workflow.py` | Scoped retrieval verification, handoff envelopes, bounded recovery, escalation and sourced resumption. |
| `app/agents/orchestrator.py`, `app/query/router.py` | Opt-in adaptive integration and explicit plan detection. |
| `app/agents/planner.py` | Retain the retrieved citation records for source verification. The ChangePlan schema and structural validator are unchanged. |
| `scripts/demo_adaptive_workflow.py`, `demo-corpus/adaptive/change-policy.md` | Five demo cases using Requests and project-authored evidence. |
| `tests/test_adaptive_workflow.py` | Adaptive decision, evidence, recovery, escalation, legacy compatibility and authorization tests. |
| `evaluation/adaptive_cases.json`, `evaluation/adaptive.py` | Initial labeled routing dataset and separate observed-run metric support. |
| `README.md`, `PROJECT_HANDOVER.md`, `P4_HANDOFF_CONTRACT.md` | Usage, architectural update, and future interfaces. |

## Demonstration results

Ran `scripts/demo_adaptive_workflow.py` using the existing 716 aligned Requests chunks/vectors and cached CodeT5+. Repository and policy lookups ran against actual files for all five cases. Cases B and E exercised the real Planner and structural validator with explicitly simulated generation and review responses. Case C reused the saved live result and made no new model calls.

| Case | Observed path | Retrieval / generation / review counts | Observed outcome |
| --- | --- | --- | --- |
| A · Correct one article in `HTTPAdapter.cert_verify` | Fast | 1 / 0 / 0 | `change_specification`, `ready_for_coding=true`, human decision `not_required`. Evidence includes `src/requests/adapters.py:L307-363` and editorial rule `AP-1`. |
| B · Coordinate response-decoding aliases | Planned | 1 / 1 / 1 | `change_plan`, structural pass and simulated semantic `pass`, `ready_for_coding=true`. Grounding includes `src/requests/utils.py:L569-591`, `src/requests/models.py:L1054-1089`, and `AP-2`. |
| C · Previously reviewed redirect-security request | Human-assisted | 1 / 0 / 0 | Saved `uncertain` review and the independent `_next` contradiction retained. Authorization also required. No coding handoff. Evidence includes `src/requests/sessions.py:L186-307`, `tests/test_requests.py:L1921-1931`, and all three original redirect rules. |
| D · Missing source file | Human-assisted | 2 / 0 / 0 | Retrieval budget exhausted without a verified repository target. No coding handoff or generation. |
| E · Required review remains uncertain | Planned → human-assisted | 1 / 2 / 2 | One simulated `revise` caused bounded revision. The next simulated review was `uncertain`. Structural validity was retained, and coding was blocked. |

The original and reviewed redirect artifacts retained their prior SHA-256 values. Vendored Requests had no changes, and the index was not rebuilt. No new live provider inference was needed for this demonstration.

## Initial routing evaluation

Ran `python -m evaluation.adaptive`. The ten hand-labeled natural requests include scope and risk annotations with explicit rationale. The first run matched 9/10 and exposed a practical explicit-plan wording gap. After fixing the shared plan-intent recognizer, the same fixtures matched 10/10, with three planned routes, two fast routes, and five escalations. All seven expected planning omissions and five expected escalations were selected. Missed and unnecessary escalation were both zero on these fixtures. This is a development fixture check that was used for tuning. It is not an independent routing accuracy estimate, natural-language intake evaluation, or policy-compliance benchmark.

The optional `--observed` input accepts a JSON list of real run observations with `planner_invoked`, `provider_calls`, and independently audited `policy_compliant`. It reports invocation rate, measured token use and provider latency, and policy compliance with audited-plan counts. No such observations were supplied in this fixture evaluation. Autonomous completion and generated-code correctness remain prospective until P4 and P5 are available.

## Regression verification

- **85 targeted tests passed** across adaptive orchestration, semantic review, Cloudflare, Planner, router and orchestrator.
- **150 root tests passed** in 82.91 seconds with cached CodeT5+. `git diff --check` passed, and the vendored-source diff was empty.
- The original live and reviewed artifacts retained SHA-256 `1d2008292f798e252fe58f9f9f50eb8da6a327c9f09dcef259354c6ea49abe82` and `ce6a7cc6f03504df7b437b3070c287a4a2f5564a5897b8f3117ede6f9e4baba2`, respectively.

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& $py -m pytest -q -p no:cacheprovider tests/test_adaptive_workflow.py tests/test_plan_reviewer.py tests/test_cloudflare.py tests/test_planner.py tests/test_router.py tests/test_orchestrator.py
& $py -m pytest -q -p no:cacheprovider
& $py scripts/demo_adaptive_workflow.py
& $py -m evaluation.adaptive
```

## Limitations and readiness

A trusted upstream assessment supplies scope, dependency, risk, ambiguity and policy relevance signals. The engine verifies the scoped evidence and decides conservatively, but does not independently recover all requirements from arbitrary free text or detect every implicit policy conflict. The file fingerprint covers the allowlisted scope rather than every project dependency. Same-model semantic checks are advisory and can miss contradictions. Case B demonstrates interface and gating behavior with simulated model responses. Case C remains blocked by the real earlier policy findings.

**Ready for a scoped, isolated P4 handoff integration.** Both input forms, scope checks, provenance, and escalation gates are available. Live planning evaluation through the adaptive path, trusted intake and authorization integration, and P4/P5 execution controls remain open. The redirect-security task is still blocked and is outside the eligible handoffs.
