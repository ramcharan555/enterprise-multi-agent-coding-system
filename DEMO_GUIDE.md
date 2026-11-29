# Supervisor demonstration guide

**Project:** Adaptive Enterprise Multi-Agent Coding System: A Knowledge-Grounded Multi-Agent Workflow for Enterprise Software Development  
**Rehearsed:** 29 November 2026, current working tree  
**Scope:** working-project demonstration. The P7 benchmark is unsealed and was not run.

## What to show

Use the built app at **http://127.0.0.1:8000**. The two most reliable on-screen records are already in **Recent runs**: a completed, live Gemma 4 Requests editorial profile and an awaiting-human Click request. The separate open-request rehearsal also completed with **live Gemma 4 and real Docker**; its raw result is in `evaluation/supervisor_live_change_rehearsal.json`. All three are actual runs, not archive replay. The missing historical A–F archive buttons are disabled and are not part of this demonstration.

| Scenario | Rehearsed result | Evidence |
| --- | --- | --- |
| 1. Repository-aware Q&A | Live Gemma 4 answered through FastAPI HTTP 200. Two cited IDs were valid; both point to `src/requests/adapters.py` (`E1` lines 307–363, `E2` lines 158–748). | `evaluation/supervisor_api_qa_rehearsal.json`; direct-service rehearsal `evaluation/supervisor_qa_rehearsal.json` |
| 2. Enterprise policy | Local lexical retrieval selected original AP-1 as applicable, with no conflict, from `demo-corpus/adaptive/change-policy.md` (SHA-256 `763a2d59c83a61d5e2b1b1b9048218e0a5e7f6742f7a0c6ccf838826548225ce`). This is a **project-authored demonstration policy**, not a real corporate policy. | `evaluation/supervisor_policy_rehearsal.json`; `python -m scripts.supervisor_policy_demo` |
| 3. Simple change | An exact, evidence-grounded open Requests request selected the fast path. **Live Gemma 4** made one coding call, generated a scoped and replay-verified patch (`1799414256ed1c2afcd86b8e614ea12575a6b76b98d8f55b54fbe265b71b7ed5`), and P5 passed. A separate **FastAPI/React editorial profile** also completed live and persists in Recent runs (ID `84d75863-99f3-4b1f-b645-66be7d424de2`). | `evaluation/supervisor_live_change_rehearsal.json`; `evaluation/supervisor_api_live_profile_rehearsal.json` |
| 4. Docker baseline/patched | The open live run used pinned Linux Docker image `sha256:3001e0913e0e1ad1d885fc167b9d02866395e1dc4234490d9947b7d93a91a20e`. Its acceptance failed on baseline and passed after patch; the existing adapter regression passed on both. A separate human-authored candidate patch repeated that result in Docker with **no model call**. | `evaluation/supervisor_live_change_rehearsal.json`; `evaluation/supervisor_docker_rehearsal.json`; `evaluation/supervisor_docker_backup_log.txt` |
| 5. Human escalation | An ambiguous Click output request selected `human_assisted` and stopped before coding or testing. FastAPI persisted an `awaiting_human` run (ID `cbac6ebb-66bb-4761-a26e-4a547479d464`). No model generation occurred. | `evaluation/supervisor_api_escalation_rehearsal.json`; `evaluation/supervisor_escalation_rehearsal.json` |

The **FastAPI editorial profile** in Recent runs uses a pinned **trusted-host Requests test profile**. Its baseline had one expected acceptance failure and its patched run passed all three checks, including the no-credentials check. The **open-request result and the separate Docker rehearsal** are the evidence for restricted Docker execution. Do not describe the UI profile's trusted-host checks as Docker.

## Setup and startup

Use PowerShell in the project root. The local `.env` is already configured for rehearsal; do not open it on screen or paste credentials into chat, slides or logs. On another machine, copy `.env.example` to `.env` and set `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, and `MODEL=cloudflare:@cf/google/gemma-4-26b-a4b-it`. The configured model ID is checked by the workflow. Python dependencies are declared in `requirements.txt`; the current `.venv` is Python 3.10.11. Docker must have its pinned Linux test image locally.

```powershell
Set-Location 'C:\Users\panth\OneDrive\Pictures\Documents\enterprise-coding-agent'
.\.venv\Scripts\python.exe -m scripts.materialize_click_snapshot
Start-Process -FilePath (Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe') -WindowStyle Hidden
docker version --format '{{.Server.Os}} {{.Server.Version}}'
docker image inspect sha256:3001e0913e0e1ad1d885fc167b9d02866395e1dc4234490d9947b7d93a91a20e --format '{{.Id}}'
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Leave that terminal running. The built React frontend is served by FastAPI at **http://127.0.0.1:8000**. For frontend development in a second terminal, use `npm.cmd --prefix frontend run dev`; Vite runs on its printed loopback URL and proxies `/api` to port 8000. On a fresh setup, run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and `npm.cmd --prefix frontend ci` first. Allow the first server import and repository check to finish before presenting; the current machine sometimes takes tens of seconds to start.

Preflight without printing secrets:

```powershell
.\.venv\Scripts\python.exe -c "import os,re; from app.llm.config import load_local_environment,configured_model; load_local_environment(); print('token present:',bool(os.getenv('CLOUDFLARE_API_TOKEN')),'account format valid:',bool(re.fullmatch(r'[0-9a-fA-F]{32}',os.getenv('CLOUDFLARE_ACCOUNT_ID',''))),'model:',configured_model())"
Invoke-RestMethod http://127.0.0.1:8000/api/v1/workflows/options | Select-Object repositories
```

At final rehearsal, both Requests and Click snapshots were consistent with **zero stale files**. Requests had 37 indexed files and 716 chunks; Click had 38 files and 921 chunks. FastAPI, built React, options and both repository source-preview endpoints returned HTTP 200 (`evaluation/supervisor_api_rehearsal.json`). Docker Engine was Linux 29.7.2 with the pinned image available. Local Cloudflare token presence, account format and the configured Gemma 4 model were checked without printing the token. Frontend: **5 tests passed**, type check passed, production build passed, and Chromium persisted-run smoke exited 0. The previous complete root suite was 221 passed and 1 skipped; nested Agent 2 was 128 passed.

## Demonstration requests and click path

### 1. Live repository Q&A

Copy this question:

> Where is HTTPAdapter.cert_verify implemented, and what does its docstring say? Cite the source.

The current React workspace does not expose the Q&A endpoint as a form. Run the FastAPI call from PowerShell while the app is open:

```powershell
$body = @{ repository='requests'; query='Where is HTTPAdapter.cert_verify implemented, and what does its docstring say? Cite the source.'; top_k=3; max_context_chunks=3 } | ConvertTo-Json
$answer = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/questions' -Method Post -ContentType 'application/json' -Body $body
$answer.answer
$answer.citation_validation
$answer.citations | Select-Object evidence_id,file_path,start_line,end_line
```

Expect valid `E1`/`E2` source citations. This is a **live Cloudflare Gemma 4 answer**, not a mock. The question is limited to the public Apache-2.0 Requests checkout and three retrieved source chunks. Network/provider availability is still required on presentation day.

### 2. Enterprise policy source

In React, click **Policy corpus**, then **change-policy.md**. Point to original rule **AP-1**. For actual relevance selection and source hash in the terminal, run:

```powershell
.\.venv\Scripts\python.exe -m scripts.supervisor_policy_demo
```

The query used in rehearsal is: **Correct the cert_verify docstring article without changing executable behavior under AP-1.** The script reads the original project-authored policy, selects AP-1 with lexical retrieval and prints its relative path, section, SHA-256 and verbatim rule. It makes **no model call**.

### 3. Live simple change and scoped patch

For the safest on-screen sequence, click the completed `cert_verify` entry in **Recent runs**. Show **Adaptive decision → Evidence → Patch → Verification** and the download links. This persisted run used the **Docstring article** execution profile and made a real Gemma 4 coding call. To create a fresh supported profile run in the UI, choose **Requests → Docstring article**; the exact assessed request fills automatically:

> CHANGE_REQUEST: In HTTPAdapter.cert_verify, fix “Verify a SSL certificate” to “Verify an SSL certificate” in the docstring.

Click **Run workflow** only when Cloudflare is available. Wait for the terminal state and report the actual result; model outputs are not guaranteed. The current rehearsal completed with fast routing, a verified patch and trusted-host profile tests passed.

For a fresh **open request that uses Docker P5**, leave the execution profile at **Custom request** and copy:

> CHANGE_REQUEST: In src/requests/adapters.py, replace "Verify a SSL certificate" with "Verify an SSL certificate" in the cert_verify docstring. Preserve executable behavior.

The local preflight found one target, applicable AP-1 and fast routing with no blockers (`evaluation/supervisor_change_preflight.json`). The first live open-request rehearsal generated and verified the scoped patch, ran the Docker tests and passed P5. Keep it distinct from the trusted-host profile shown in Recent runs.

### 4. Actual Docker testing

Open `evaluation/supervisor_live_change_rehearsal.json` to show the live open request's `coding`, `testing.baseline`, `testing.patched`, `comparison` and `policy_verification`. The acceptance test failed before and passed after; the reviewed adapter regression passed on both snapshots; AP-1 was verified by checks. The original Requests snapshot remained unchanged.

For a model-independent backup that **executes actual Docker tests**, run:

```powershell
.\.venv\Scripts\python.exe -m scripts.smoke_docker_testing
```

This uses a **human-authored candidate patch**, not Gemma output. The first backup rehearsal exited 0 (`evaluation/supervisor_docker_backup_log.txt`); it uses a bounded 90-second timeout because container startup can be slow on this machine. Do not claim this backup proves model quality.

### 5. Correct human escalation

In React, click the awaiting-human Click entry in **Recent runs**. Show its human-intervention notice and missing-evidence reasons. A fresh request can be copied into **Click → Custom request**:

> CHANGE_REQUEST: Make Click command output shorter across the application. The target command and fields to preserve have not been specified.

The API rehearsal ended `awaiting_human`, chose `human_assisted`, and had **no coding, testing or model generation**. This is correct for a request without a target command or required output fields. Do not click **Cancel workflow** on the preserved rehearsal record unless you intentionally want to change its state.

## Screenshots and backup evidence

- `evaluation/supervisor_screenshots/requests-workspace.png` — verified Requests workspace and unavailable archive labels.
- `evaluation/supervisor_screenshots/click-source.png` — Click selector and `src/click/core.py` preview with no stale-source error.
- `evaluation/supervisor_screenshots/policy-source.png` — original AP-1 document in React.
- `evaluation/supervisor_screenshots/live-completed-decision.png` and `live-completed-verification.png` — persisted live profile run.
- `evaluation/supervisor_screenshots/human-escalation.png` — corrected awaiting-human Click run, showing Click, 38 indexed files, 921 chunks and Click snapshot `1c44f007f6`.
- `evaluation/supervisor_screenshots/human-escalation-before-identity-fix.png` — preserved earlier incorrect screenshot with Requests counts and workspace label; historical debugging evidence only. The earlier `*-before-switch-fix.png` screenshots preserve the separate stale-source error.

The final Chromium regression (`node frontend/tests/current.browser.mjs`) opened the completed Requests run, the awaiting-human Click run, and switched between them twice. It verified both source previews, their distinct file and chunk counts, the Click human-intervention notice, and no browser page errors. It delayed a Requests workspace API response until after Click was reselected and confirmed that the stale response did not replace the Click index or run context. The interface uses persisted run repository metadata and accepts an index only when its repository and snapshot match the selected run; while the matching index loads, counts remain blank.

If the network is unavailable, show the **actual saved first-attempt records** and the Docker backup command. Label saved records as prior live executions, not a fresh model call. `evaluation/supervisor_api_qa_rehearsal.json` holds the live API answer with validated citations; `evaluation/supervisor_policy_rehearsal.json` holds local original policy evidence; `evaluation/supervisor_api_live_profile_rehearsal.json` holds the completed UI run; `evaluation/supervisor_api_escalation_rehearsal.json` holds the stop. No result was fabricated.

## Known limitations

- Eight pinned historical P3–P5 JSON archives are missing. The Experiment library reports them unavailable; do not select those buttons or claim replay.
- The conservative open-request assessor safely escalates broad, combined, cross-file, create and behavioral tasks. The five supervisor scenarios use supported paths; they do not prove general autonomous success.
- Live Click pilot B previously generated a verified patch but its model-proposed acceptance test was rejected, so that result is **incomplete**. Do not use it as a success example. The passing Click application smoke used a **synthetic provider** with real retrieval/P4/Docker, and must be labeled synthetic.
- The persisted Requests editorial profile uses trusted-host reviewed tests. The separate open request and Docker backup provide isolated Docker evidence. Do not blur the execution backends.
- Q&A and live change generation need Cloudflare connectivity and valid local credentials. The source sent in rehearsal was public Requests code and a short project-authored demonstration policy. Never display `.env`.
- P7 candidate tasks lack independent evaluator tests and sealing. No held-out comparison has run.
- The five supervisor scenarios do not exercise a live Planner path. For a clearly labeled **existing fixture demonstration**, run `.\.venv\Scripts\python.exe -m pytest -q tests/test_adaptive_workflow.py -k planned_and_explicit_paths_invoke_only_one_planner` (4 passed at final rehearsal). This tests the Planner handoff and invocation bound with fixtures; it is not a fresh live Gemma Planner success. On screen, explain that the five agents are Retriever, Adaptive Decision, Planner, Coding and Testing; the shown fast path legitimately records zero Planner invocations.

## Five-minute supervisor presentation script

| Time | Say and show |
| --- | --- |
| 0:00–0:35 | “This system grounds coding decisions in a pinned repository snapshot and sourced project policy, then verifies a patch before completion.” Show Requests **Index verified** and repository file count. |
| 0:35–1:15 | Run the live Q&A PowerShell call. Point to valid `E1`/`E2` citations in `src/requests/adapters.py`; distinguish retrieved source from the generated answer. |
| 1:15–1:50 | Open **Policy corpus → change-policy.md** and run `scripts.supervisor_policy_demo`. Show AP-1, original path and SHA-256. Say it is a demonstration policy. |
| 1:50–3:25 | Open the completed `cert_verify` Recent run. Show fast decision, scoped patch, baseline failure and patched pass. Say it was a live Gemma 4 call and explain that this UI profile used pinned trusted-host tests. |
| 3:25–4:15 | Show the separate live open-request Docker result or run the Docker backup smoke. Point to the pinned image, fail-before/pass-after acceptance and unchanged regression. Clearly identify the backup patch as human-authored. |
| 4:15–4:45 | Open the awaiting-human Click run. Explain why an underspecified output request stops before coding or testing. |
| 4:45–5:00 | Close: “The working demo is verified; the broad A–F pilots and independently sealed P7 benchmark remain future research work.” |

