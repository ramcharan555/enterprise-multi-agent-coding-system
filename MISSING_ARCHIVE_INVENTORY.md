# P3–P5 historical output inventory — 29 November 2026

The production replay code expects these files at the project root. Their hashes remain pinned in app/workflows/engine.py. None is present in this checkout, any Git revision inspected, or the adjacent enterprise-coding-agent.zip backup. The user confirmed that no original copies are available. No historical output was fabricated or re-created.

| Expected root file | Pinned SHA-256 | Replay cases |
| --- | --- | --- |
| P4_FAST_PATH_OUTPUT.json | 309579c79e8d6cf19e0cecfff167e4d000f5cab75f05f37542d10f6 | A, F |
| P4_PLANNED_PATH_OUTPUT.json | 880132340ee2e5f79efa93eab7b7946f6e20422eb6a8d264c3ce764bc218f228 | C |
| P3_REVIEWED_LIVE_OUTPUT.json | ce6a7cc6f03504df7b437b3070c287a4a2f5564a5897b8f3117ede6f9e4baba2 | D |
| P5_CASE_A_OUTPUT.json | d7e112b30d3a3e75da78d81272e953d4c79c776312a5a15344724f594c013753 | A |
| P5_CASE_B_OUTPUT.json | 5d5924e60a0645d2d3184528e0f566c4a044977980f4496ac37a98 | B |
| P5_CASE_C_OUTPUT.json | 08c7a2c7015d13f6191d7b2ff77fcbb936cd7c9e835ff07fc7a705156fef72be | E |
| P5_CASE_E_OUTPUT.json | f47db0ee3fb98cc0bee0f403080294672cc68f19c0bc5908887dd82985187616 | D |
| P5_CASE_F_OUTPUT.json | db9906f52c5870ad5149518a2d40b18f4c9ff51a9ff8d4fa7b572e33f2015f2a | F |

The workflow options endpoint now reports unavailable archives and the React library disables their replay controls. Production replay continues to verify the pinned bytes and returns HTTP 409 when an archive is missing or altered. tests/workflow_contract_fixture.py contains separately labeled synthetic data for API contract tests; it does not enter the production archive path or support any historical outcome claim.
