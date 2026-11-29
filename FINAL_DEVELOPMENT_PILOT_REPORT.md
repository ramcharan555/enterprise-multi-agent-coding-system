# Final development pilot report

**Status: incomplete, 29 November 2026.** Current attempts are development evidence, not held-out evaluation. Each first result is retained under `evaluation/`; failures and partial outcomes were not rewritten.

| Case | Current evidence | Remaining requirement |
| --- | --- | --- |
| A · unseen Requests | `evaluation/development_live_case_A_2026-11-29.json`: a novel combined `cert_verify` docstring request retrieved source evidence, then conservative assessment selected `human_assisted` because it could not establish exact scope and policy. No patch or test execution. | Grounded assessment of a novel task, live patch and Docker checks. |
| B · unseen Click | `evaluation/development_live_case_B_2026-11-29.json`: live Gemma 4 selected fast path and produced a scope-verified patch (`4d2e9a6b51b11611445070564e0523ff53d7b4b622195f74c58f8e38c0829ca2`). Docker baseline and patched tests completed; the generated acceptance proposal failed static validation, leaving AP-1 and requested behavior unverified. P5 returned `incomplete`. | Live validated acceptance fail-before/pass-after with policy verification. |
| C · complex cross-file | `evaluation/development_live_case_C_2026-11-29.json`: two-file Requests request retrieved evidence, but assessment chose `human_assisted` before Planner/P4/P5. Missing pinned planned-path archive cannot substitute. | Genuine planning, validated handoff, live patch and isolated checks. |
| D · controlled new file | `evaluation/development_live_case_D_2026-11-29.json`: explicit Click new-file request chose `human_assisted` before Planner/P4/P5. Lower-level P4 create/replay and planned handoff unit tests pass. | Live application handoff with authorized destination and Docker behavior. |
| E · bounded repair | `evaluation/development_live_case_E_2026-11-29.json`: Requests predicate request chose `human_assisted` before any code or test run. P5 repair unit tests pass. | Real failing regression and bounded Gemma repair with retest. |
| F · conditional escalation | `evaluation/development_live_case_F_2026-11-29.json`: an ambiguous Click output request retrieved pointers, chose `human_assisted` and stopped before planning, coding and testing. | This case demonstrates the safe stop; an independent reviewer must still assess the criteria. |

`evaluation/development_click_application_smoke_policy_bound.json` uses a deterministic **synthetic provider** with real Click retrieval, adaptive routing, P4 and restricted Docker P5. It selected fast path, verified patch `bbb20548a0d9c37cf345833c1364ccb04d8cc46f2152e071803f469e4d9ae8ed`, kept `test_basic_functionality` passing, and observed a generated acceptance fail before/pass after. AP-1 was verified by that check. It establishes Click application wiring, not live model quality. Earlier separate smoke records preserve Docker unavailability, timeout and missing-evidence outcomes encountered during integration.

The pinned P3–P5 archives remain absent and are inventoried in `MISSING_ARCHIVE_INVENTORY.md`; no substitute historical evidence was created. Missing calls, tokens, latency, patch hashes and test outcomes are never inferred for unrun cases.
