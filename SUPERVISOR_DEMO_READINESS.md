# Supervisor demonstration readiness — 29 November 2026

**SUPERVISOR DEMO READY — ALL REQUIRED SCENARIOS VERIFIED.** This is readiness for the five working-project demonstrations, not for the unsealed P7 research benchmark. Use [DEMO_GUIDE.md](DEMO_GUIDE.md) for exact startup commands, copyable requests, backup commands, screenshots and the five-minute script.

| Scenario | Rehearsed result | Evidence |
| --- | --- | --- |
| Live repository-aware Q&A | FastAPI returned HTTP 200 and a live Gemma 4 answer with two validated Requests source citations. | `evaluation/supervisor_api_qa_rehearsal.json` |
| Enterprise policy retrieval | Local retrieval selected original project-authored AP-1 with path, section and SHA-256. No model call. | `evaluation/supervisor_policy_rehearsal.json`; `scripts/supervisor_policy_demo.py` |
| Simple change | Live Gemma 4 generated a scoped, replay-verified Requests patch. A separate live FastAPI Requests editorial profile completed and remains in Recent runs. | `evaluation/supervisor_live_change_rehearsal.json`; `evaluation/supervisor_api_live_profile_rehearsal.json` |
| Actual Docker comparison | The live open-request acceptance failed on baseline and passed patched; regression passed both. A separate human-authored backup patch repeated the comparison in restricted Docker. | `evaluation/supervisor_live_change_rehearsal.json`; `evaluation/supervisor_docker_rehearsal.json`; `evaluation/supervisor_docker_backup_log.txt` |
| Human escalation | Ambiguous Click request stopped at `awaiting_human`, without coding, testing or model generation. | `evaluation/supervisor_api_escalation_rehearsal.json`; `evaluation/supervisor_screenshots/human-escalation.png` |

## Final application verification

- Requests index: consistent, 37 files, 716 chunks. Click index: consistent, 38 files, 921 chunks. Both current source previews loaded through FastAPI.
- Frontend: 5 unit tests passed; TypeScript check and production build passed. Chromium smoke exited 0 after switching Requests → Click, opening both persisted runs, checking repository labels, matching counts, source previews and Click escalation. A deliberately delayed Requests workspace response did not overwrite Click. Regression: `frontend/tests/current.browser.mjs`.
- Corrected screenshot: `evaluation/supervisor_screenshots/human-escalation.png`. Prior incorrect image retained at `evaluation/supervisor_screenshots/human-escalation-before-identity-fix.png`.
- Local Cloudflare token is present, account ID format is valid, and configured model is `cloudflare:@cf/google/gemma-4-26b-a4b-it`. Docker Linux Engine 29.7.2 and pinned image `sha256:3001e0913e0e1ad1d885fc167b9d02866395e1dc4234490d9947b7d93a91a20e` were available. No credential values were captured.
- Existing Planner handoff fixture: 4 tests passed using `pytest -k planned_and_explicit_paths_invoke_only_one_planner`. This is a fixture demonstration, not a fresh live Planner run.

## Presentation checklist

1. Keep `.env` off screen. Confirm Cloudflare access, both indexes and Docker image using the preflight commands in the guide.
2. Start FastAPI and open built React at `http://127.0.0.1:8000`. Show Requests index, then Click index and source preview.
3. Run the live Q&A PowerShell request; show its validated source citations. If the provider is unavailable, identify the saved JSON as a prior live result.
4. Show AP-1 from the original policy document and run the local retrieval backup.
5. Open the completed Requests Recent run. Label its verification **trusted-host**. Show the separate live open-request JSON and/or run the backup Docker smoke for actual restricted Docker testing.
6. Open the awaiting-human Click Recent run. Confirm Click identity, 38 files, 921 chunks, Click snapshot and the intervention reasons. Do not cancel the preserved run.
7. Explain Planner using the labeled fixture if time permits. State that the demonstrated fast route correctly skips Planner.

## Remaining limitations

- Eight historical pinned output archives are unavailable; archive replay buttons remain disabled. No archive result is substituted.
- The React form does not expose Q&A; use the documented FastAPI PowerShell request.
- The completed UI editorial profile uses reviewed trusted-host tests. The separate live open-request and backup smoke provide Docker evidence. The backup candidate patch is human-authored; the passing Click integration smoke uses a synthetic provider.
- Fresh live model calls depend on provider connectivity and can vary. Saved screenshots and JSON records are prior rehearsals, not fresh generation.
- Broad, cross-file, create and behavioral requests may correctly escalate. Existing five scenarios do not establish general autonomy or a live Planner success.
- P7 evaluator tests, independent sealing and held-out comparison remain outstanding. No P7 run was started for this demo finalization.
