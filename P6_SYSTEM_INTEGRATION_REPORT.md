# P6 system integration report

P6 integrates the existing Requests and policy retrieval, adaptive decision engine, Planner, Coding Agent, and Testing Agent in a developer workspace. The supported local workflow produces an independently verified patch and report or records exactly why it needs human intervention.

## Application

React and TypeScript render a request editor, execution history, repository and policy browsers, and run tabs for activity, evidence, plan, patch, and verification. The unified diff keeps separate original and proposed line numbers with added and removed lines. FastAPI serves the production bundle and the independent workflow endpoints. The original repository Q&A endpoint and response contract remain available.

The repository workspace verified 37 indexed Python files, 716 chunks, and 716 vectors with matching IDs. Every chunk ID was represented in the graph, and all indexed excerpts matched the current source. The workspace snapshot used for the live run was `46421f38090b597e6cdbac25c952a7b08e97b982b9a43f678071b6708cf1df8e`. The UI exposes the repository revision recorded by the index and its current content-derived identity. P6's freshness check covers the indexed inventory. The enterprise workspace exposes three source documents labeled as project-authored demonstration policies.

| Files | Responsibility |
| --- | --- |
| `app/workflows/api.py`, `store.py` | Intake, local authorization, transactional SQLite state, events, interventions, and exports. |
| `app/workflows/engine.py`, `workspace.py` | P1–P5 adapter, fixed profile intake, bounded source preview, snapshot identity, pinned archive replay, and artifact verification. |
| `app/api.py`, `app/agents/{orchestrator,adaptive_workflow,planner,coding_agent,testing_agent,knowledge_adapter}.py` | Dedicated router, opt-in progress callbacks, and allowlisted policy loading through Agent 2. |
| `frontend/` | React UI, typed API model, unified diff and verification views, Vite build, and browser smoke. |
| `tests/test_workflow_api.py` | API, state, replay, download, authorization, and safety regressions. |

### API and state

Workflow routes share `/api/v1/workflows`.

| Method and path | Purpose |
| --- | --- |
| `POST /`, `GET /` | Create a live request or list recent runs. The canonical path omits the trailing slash. |
| `GET /options`, `POST /demos/{case}` | List templates and available archive cases, or open a pinned archive. |
| `GET /workspace`, `GET /workspace/source?path=…`, `GET /policies` | Index status, inventory, bounded source with symbols, and approved policy documents. |
| `GET /{id}`, `GET /{id}/events` | Read the current record, status and ordered activity. |
| `GET /{id}/sections/{section}` | Request decision, evidence, constraints, plan, patch, testing, escalation or metrics directly. |
| `POST /{id}/resume`, `POST /{id}/cancel` | Record a permitted human action against the exact revision. |
| `GET /{id}/artifacts/patch`, `GET /{id}/artifacts/report` | Download verified patch bytes or export a terminal JSON report. |

Live state starts at `created`, then moves through `retrieving` and `assessing`. `planning` and `reviewing` occur conditionally. Eligible work continues through `coding`, `validating_patch` and `testing`, with a bounded `repairing` loop for trusted regressions. Outcomes include `completed`, `awaiting_human`, `incomplete`, `failed`, `interrupted` and `cancelled`. Polling reads persisted events emitted by the agents. Archive playback records only the actual archive-load events and retains the original result data and SHA-256. Interrupted jobs are marked at startup and require a fresh request.

### Human intervention and safety

- The server owns two exact low-risk Requests assessments. Custom requests retrieve real evidence and escalate until a verified scope is available. A local operator can clarify an eligible custom request as one of the exact supported scopes or request one same-scope retry for a coding-provider failure. The new attempt records the prior result and re-runs assessment. Known policy conflicts have no approval or override action.
- Execution is serialized in one API process. Transactional state transitions, revision checks, a workspace snapshot check and an optional idempotency key prevent duplicate progression. Cancellation applies to queued or waiting live requests. In-flight model calls and pytest executions run within their existing bounded timeouts.
- Workflow routes accept only loopback and expected local hosts. Browser writes require the local client header and a matching origin when provided. This is a local-operator trust model without production identity or role-based authorization.
- The API uses bounded allowlists for source and policy reads and serves artifacts by validated workflow ID. Artifact checks require the stored result digest, exact patch bytes, bound source manifest and current workspace identity. Configured Cloudflare values are rejected at intake and redacted from persisted output.
- Docker and Podman were unavailable. WSL returned access denied. P5 runs only the pinned Requests source variants and trusted pytest selectors with its audited child process and credential-free environment. Arbitrary generated code and tests remain outside this trusted-host policy.

## Demonstrations

### New live editorial workflow

Run `cecd7870-5c01-46f8-972d-edf0a7ebdd7f` used `@cf/google/gemma-4-26b-a4b-it` through Cloudflare Workers AI. The provider generated one exact replacement in the `HTTPAdapter.cert_verify` docstring. The scoped evidence included `src/requests/adapters.py:L307-363` and three other verified pointers in that file. Agent 2 retrieved AP-1 as constraint `C2` from `demo-corpus/adaptive/change-policy.md`, requiring a documentation-only change and Python syntax verification.

The fast path recorded zero detailed Planner invocations, one coding attempt, zero repair cycles, and no required human approval. P4 passed scope, replay, and syntax checks. The original test run had two passes and one expected editorial acceptance failure. The patched run had three passes, including the existing request-URL regression and credential-free environment check. Both had zero errors and zero skips. AP-1 was recorded as verified by the named checks.

Cloudflare reported 8,300 input tokens and 328 output tokens, with 8,273.3 ms model latency. The workflow took 13,346.3 ms, including 1,792.4 ms of P5 verification. Download returned the same SHA-256 recorded by P5, `1799414256ed1c2afcd86b8e614ea12575a6b76b98d8f55b54fbe265b71b7ed5`. The [live report](P6_LIVE_EDITORIAL_OUTPUT.json) and [verified patch](P6_LIVE_EDITORIAL.patch) are separate local evidence files.

The first live attempt inside the restricted execution environment failed to connect to Workers AI and correctly escalated. The network-enabled attempt made the single successful model call above. No model fallback was used.

### Browser and archive cases

The built application was exercised in Chromium at 1440 × 1060. The browser test checked the six archives, verified patch download, the Requests symbol browser, the original redirect policy, and a fresh custom request that retrieved evidence, escalated, then was cancelled.

| Case | What the workspace displayed |
| --- | --- |
| A · Localized docstring change | Archive of real generation and real pytest. Detailed planning skipped, verified patch downloadable. A separate new live run is recorded above. |
| B · Behavioral acceptance | Archive of live Gemma 4 plus real pytest. Four original checks passed and one acceptance check failed as expected. All five passed with the patch. |
| C · Conditional planning | Archive of simulated Planner, review and coding with real structural checks. It displays the plan, constraints, steps, and scope, with completion incomplete because no P5 run was recorded. |
| D · Redirect-security escalation | Archive of an unresolved policy contradiction and earlier live review evidence. Human intervention is visible and coding and patch download remain blocked. |
| E · Automated repair | Archive with real pytest and simulated generation. A previously passing case regressed on the initial patch. A single simulated repair restored all five required checks. |
| F · Execution safety | Archive with an unsafe selector and test proposal rejected and two real trusted-run timeouts. There is no verified completion or patch download. |

Screenshots from the implemented application are available for the [workspace](docs/p6/workspace.png), [live editorial run](docs/p6/live-editorial.png), [behavioral verification](docs/p6/behavioral-verification.png), [planned change](docs/p6/planned-change.png), and [policy escalation](docs/p6/policy-escalation.png). The saved live run was reopened through the current application against its original workflow database.

## Automated verification and startup

| Check | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Targeted backend and agent regression suite | 142 | 0 | 1 |
| Root pytest suite | 202 | 0 | 1 |
| Frontend unit tests | 3 | 0 | 0 |
| Chromium application smoke | 1 | 0 | 0 |

The final targeted suite took 24.16 seconds and the final root suite took 102.50 seconds. Both skipped the native Windows symlink test. One earlier root run failed the existing P5 timeout classification assertion with a missing failure category. That assertion passed in the final targeted and root runs. The intermittent cause was unconfirmed.

Frontend type checking passed. Vite built the production application with approximately 232.67 kB JavaScript and 13.02 kB CSS before compression. Initial browser verification found a mismatch between the create response and run detail contract. The creation route now returns the full record, and the Chromium rerun passed.

```powershell
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
& $py -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Open [the local developer workspace](http://127.0.0.1:8000). Configure Gemma 4 using the existing backend `.env` or process environment. To reproduce the successful workflow, select **Docstring article**, then **Run workflow**. The initial live request was also exercised using the HTTP API with `POST /api/v1/workflows`, body `{"template":"editorial"}` and header `X-Workflow-Client: local`. Poll the returned run ID and download the patch after verified completion.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& $py -m pytest -q -p no:cacheprovider tests/test_workflow_api.py tests/test_api.py tests/test_testing_agent.py tests/test_coding_agent.py tests/test_adaptive_workflow.py tests/test_plan_reviewer.py tests/test_cloudflare.py tests/test_planner.py tests/test_router.py tests/test_orchestrator.py
& $py -m pytest -q -p no:cacheprovider
git diff --check
git diff --exit-code -- repositories/requests
```

Browser reproduction commands are in the [README](README.md#developer-workspace-p6). This machine installed the optional driver with `npm.cmd install --offline --no-audit --no-fund --no-save --package-lock=false https://registry.npmjs.org/playwright-core/-/playwright-core-1.62.1.tgz` and ran `node tests/workspace.browser.mjs`.

## Readiness

**P6 COMPLETE — READY FOR P7** for the local, indexed Requests and trusted-host workflow. The live editorial run validates conditional autonomous completion. The archives and browser tests demonstrate planned views, behavioral verification, real regression detection with simulated repair, and unresolved blockers. Production authorization, multi-worker coordination, arbitrary repository onboarding, secure isolation for unseen code, and live behavioral testing of the complex planned example remain outside this evidence. The [P7 evaluation handoff](P7_EVALUATION_HANDOFF.md) identifies the datasets and open research questions.
