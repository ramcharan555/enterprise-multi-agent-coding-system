# enterprise-multi-agent-coding-system

## Planner (P3)

Change requests are routed to the Planner when explicitly prefixed with
`CHANGE_REQUEST:` / `change_request:` or when an implementation request also
mentions enterprise, compliance, policy, or security requirements. Ordinary
coding queries retain the existing `coding` route.

The Planner API is `app.agents.planner.run_planner(request, *, code_context,
constraints, model)`. Its result contains `plan`, `valid`, `validation_errors`,
`limitations`, `attempts`, `error`, and grounding. Cloudflare runs also report
request latency and any provider-reported token usage. The default is Workers
AI Gemma 4. Set `MODEL=provider:model` to select another model, or inject a
model for deterministic tests.

`AgentOrchestrator` accepts the existing Agent 1 `toolkit` plus optional
`knowledge_agent` and `planner_model` instances. Agent 1 is queried through its
repository search tool and graph metadata. The project includes a redirect
demonstration policy in `demo-corpus/redirect`. Set `KNOWLEDGE_CORPUS_DIR` to a directory
of `.md`, `.txt`, `.rst`, `.pdf`, `.docx`, or `.html` source documents to ingest
them through Agent 2's existing loaders, section parser, chunker, and hybrid
retriever. Markdown and text ingestion use the core workspace dependencies;
PDF, DOCX, and HTML documents need Agent 2's optional `pypdf`, `python-docx`,
and `beautifulsoup4` packages, respectively. Without a configured corpus (or
when retrieval returns no cited evidence), a change request fails explicitly
rather than planning from invented policies. Evidence is normalized to
per-run IDs while retaining the original source reference.

Validation checks repository paths and symbols, evidence ranges and pointers,
step dependency structure, and constraint coverage. It establishes structural
grounding only; it does not prove code correctness, security, or plan quality.
Generation makes at most two repairs after its initial attempt. For non-Cloudflare
providers, install `langchain` and the integration and credentials for the
provider selected by `MODEL`. To test without a live model, inject a
mock implementing `with_structured_output(ChangePlan)` and `invoke(prompt)`.

### Cloudflare Workers AI setup and live demo

Use Python 3.11 and run these commands from the repository root. The checked-in
Requests index is ready to use. Agent 1 requires the CodeT5+ model to be cached
or downloaded on first use.

```powershell
py -3.11 -m venv .venv  # Skip if the project environment already exists.
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip install numpy networkx torch 'transformers==4.46.3' 'pydantic>=2'
```

Enter the API token in a masked prompt. These values apply to the current
PowerShell session. For persistent local configuration, copy `.env.example` to
the ignored `.env` file and fill it using a local editor. An explicit shell
variable takes precedence over `.env`. Use the account-scoped Workers AI API
token from the dashboard. Cloudflare documents Workers AI Read and Edit for
custom-created tokens. [Cloudflare REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)

```powershell
$env:CLOUDFLARE_ACCOUNT_ID = Read-Host 'Cloudflare Account ID'
$env:CLOUDFLARE_API_TOKEN = [System.Net.NetworkCredential]::new('', (Read-Host 'Workers AI API token' -AsSecureString)).Password
$env:MODEL = 'cloudflare:@cf/google/gemma-4-26b-a4b-it'
$env:CLOUDFLARE_TIMEOUT_SECONDS = '120'
$env:KNOWLEDGE_CORPUS_DIR = 'demo-corpus/redirect'
$request = "CHANGE_REQUEST: Modify HTTP redirect handling to prevent HTTPS-to-HTTP downgrade redirects while complying with the project's redirect security policy."
$hints = 'Session resolve_redirects test_auth_is_stripped_on_http_downgrade test_should_strip_auth_http_downgrade test_manual_redirect_with_partial_body_read'
try {
    & $py scripts/test_cloudflare_connection.py
    if ($LASTEXITCODE -ne 0) { throw 'Workers AI smoke test failed.' }
    & $py scripts/demo_planner.py --live --request $request --repository-hints $hints --output P3_LIVE_OUTPUT.json
    if ($LASTEXITCODE -ne 0) { throw 'Strict live Planner run failed.' }
} finally {
    Remove-Item Env:CLOUDFLARE_API_TOKEN -ErrorAction SilentlyContinue
    Remove-Item Env:CLOUDFLARE_ACCOUNT_ID -ErrorAction SilentlyContinue
}
```

To select the alternative, set `MODEL` to
`cloudflare:@cf/meta/llama-3.3-70b-instruct-fp8-fast` before running the smoke test.
`CLOUDFLARE_BASE_URL` optionally overrides the HTTPS API base for a trusted
gateway that is authorized to receive your token. The default uses Cloudflare's
account-scoped `/ai/v1` base. The adapter uses Chat Completions and validates
prompted JSON locally because Cloudflare's JSON Mode support list does not list
Gemma 4. [Chat Completions compatibility](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/) · [JSON Mode support](https://developers.cloudflare.com/workers-ai/features/json-mode/)

`--live` exits nonzero on missing setup, provider failure, or an invalid plan.
`--output` saves a valid strict live result to a new, ignored JSON file. Choose a
new output path to retain a previous run. Review the plan's substantive policy
coverage using [the integration report](P3_CLOUDFLARE_INTEGRATION_REPORT.md).
For a labeled fixture run use `& $py scripts/demo_planner.py --mock`. With no
mode flag, an incomplete setup can still trigger the labeled fixture demo.

### Review a live plan before implementation

Add `--review` to a strict `--live` run to enable semantic review. Each
structurally valid draft is checked against the same repository excerpts and
original policy sources. A `revise` verdict feeds the prior draft and actionable
findings back to the Planner. The run allows three new generation attempts and
three review calls at most. A baseline without prior human findings consumes a
review call only. When human findings reject the baseline, the Planner must
produce a changed draft before the reviewer can assess it. Use `--review-budget`
to lower the separate review-call limit.

To review the earlier redirect plan, use the same `$request` and `$hints` as
above and run this from the repository root after configuring the provider:

```powershell
& $py scripts/demo_planner.py --live --review --baseline P3_LIVE_OUTPUT.json `
    --review-feedback demo-corpus/redirect-review-feedback.md --request $request `
    --repository-hints $hints --output P3_REVIEWED_LIVE_OUTPUT.json
```

The reviewed artifact preserves drafts, validation, review findings and any
provider metrics even if the process exits `1` with a review blocker. The
original `valid` field still reports structural validation. A semantic `pass`
makes a plan eligible for human approval. Approval is pending and P4 readiness
is false until a human decides. Model judgments require independent review.

### Adaptive change handoffs (P3.5)

Pass a `TaskAssessment` as `adaptive=` to `AgentOrchestrator.run()` to opt in.
The adaptive workflow verifies assessed source scope and original policy evidence,
then selects `fast`, `planned`, or `human_assisted`. A fast or validated planned
handoff with acceptable risk can be ready for future coding without human
approval. A sourced human decision is required for an authorization-gated task.
Repository Q&A and explicit P3 planning remain available through the existing
entry points. This milestone prepares inputs for coding and testing.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv\Scripts\python.exe scripts/demo_adaptive_workflow.py
.\.venv\Scripts\python.exe -m evaluation.adaptive
```

The demo uses real Requests retrieval and project-authored policies. Planning
and review completions in cases B and E are explicitly simulated. Case C reads
the archived `P3_REVIEWED_LIVE_OUTPUT.json` and retains its recorded blocker.
See [the P3.5 report](P3_ADAPTIVE_ORCHESTRATION_REPORT.md) and
[P4 handoff contract](P4_HANDOFF_CONTRACT.md).

### Isolated patch generation (P4)

Pass `coding_agent=CodingAgent()` together with `adaptive=TaskAssessment(...)`
to the existing Python orchestrator. P4 consumes the fresh eligible handoff,
verifies its snapshot and scope again, and returns a reproducible patch for a
future P5. It never applies that patch to the original repository.

From the repository root, use the Cloudflare configuration above and a cached
CodeT5+ model. Git must be available on `PATH`. Case A calls real Gemma 4 in
strict mode. Case B uses simulated Planner, reviewer and edit completions. Cases
C and D verify an archived blocker and a simulated scope violation.

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:MODEL = 'cloudflare:@cf/google/gemma-4-26b-a4b-it'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
$out = Join-Path $env:TEMP ('p4-demo-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $out | Out-Null
& $py scripts/demo_coding_agent.py --case A --output-dir $out
& $py scripts/demo_coding_agent.py --case B --output-dir $out
& $py scripts/demo_coding_agent.py --case C
& $py scripts/demo_coding_agent.py --case D
```

Successful A and B runs save `.patch` and `_OUTPUT.json` in the chosen
directory. They refuse to overwrite existing artifact names. See the
[P4 report](P4_CODING_AGENT_REPORT.md) and [P5 handoff contract](P5_HANDOFF_CONTRACT.md).

### Independent patch verification (P5)

The optional `testing_agent=TestingAgent(profile)` argument on adaptive coding
runs compares an eligible patch against its original snapshot. It can request
bounded P4 repair when a trusted baseline test demonstrably regresses. The
local host profile runs only pinned Requests source, reviewed patch variants
and trusted tests. Unapproved source and arbitrary generated tests stay blocked.

From the repository root, use the existing `.venv`, Git on `PATH`, the checked-in
Requests tree and cached CodeT5+. Case A requires the saved P4 fast artifact and
patch. Case B makes a single live Gemma 4 coding call using the local provider
configuration above. C uses simulated coding completions and real pytest runs.
D through F exercise failure handling and safety gates.

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:MODEL = 'cloudflare:@cf/google/gemma-4-26b-a4b-it'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
$out = Join-Path $env:TEMP ('p5-demo-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $out | Out-Null
foreach ($case in @('A', 'B', 'C', 'D', 'E', 'F')) {
    & $py scripts/demo_testing_agent.py --case $case --output-dir $out
    if ($LASTEXITCODE -ne 0) { throw "Unexpected P5 demo result for case $case" }
}
```

Each case saves its verification JSON. Eligible completions also save the final
patch bytes. D, E, and F exit successfully when the expected block is observed.
See the [P5 report](P5_TESTING_AGENT_REPORT.md) and [P6 contract](P6_HANDOFF_CONTRACT.md).

### Developer workspace (P6)

Use Python 3.10 or 3.11, Node.js 24 and Git from the project root. Dependency markers in `requirements.txt` select LangChain 1.4.10 and langchain-openai 1.7.4 for Python 3.10, or LangChain 1.5.2 and langchain-openai 1.8.5 for Python 3.11+. The first local retrieval needs CodeT5+ in the model cache. The Click application snapshot must be materialized from the original checkout and verified index before selecting Click.

```powershell
py -3.10 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m scripts.materialize_click_snapshot
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
& $py -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Open [the developer workspace](http://127.0.0.1:8000). For frontend development, leave FastAPI running and use `npm.cmd --prefix frontend run dev` from another terminal. Open the loopback Vite URL it prints. Use one FastAPI process per workspace database.

- **New change request** supports registered Requests and Click snapshots, plus the historical trusted Requests profiles. Open requests retrieve source and policy evidence, then run only when the conservative assessment establishes exact scope. The current assessor does not autonomously route general cross-file, creation or behavioral requests.
- **Experiment library** lists six historical cases with explicit availability. The pinned P3–P5 JSON archives are absent on this checkout and the available backup; the user confirmed no originals are available. The workspace verifies their original hashes before replay, and the UI disables unavailable cases. See `MISSING_ARCHIVE_INVENTORY.md`.
- **Repository and Policy corpus** expose indexed source, symbol line ranges and the three project-authored demonstration policies. P6 loads the exact mapped policy document for each profile. The earlier Q&A API remains available at `POST /api/v1/questions`.
- **Run activity** displays recorded transitions, decisions, evidence, planning results, verified test outcomes and eligible human actions. Download the report from a terminal run and the patch from a verified completion. Runs persist in `.workspace/runs.sqlite3`.

Live generation uses the existing [Cloudflare setup](#cloudflare-workers-ai-setup-and-live-demo). Put local secrets in the backend `.env` or process environment. Use `MODEL=cloudflare:@cf/google/gemma-4-26b-a4b-it`. The browser receives sanitized results. The workspace trusts the local operator on loopback. Its execution policy permits only the reviewed P5 source profiles and trusted tests.

To check the frontend, run the following PowerShell commands.

```powershell
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

For the optional Chromium smoke test, start FastAPI with the built frontend first. Install the optional browser-test driver inside `frontend` and point it at an installed Chromium-family browser.

```powershell
Push-Location frontend
npm.cmd install --no-save --package-lock=false playwright-core@1.62.1
$env:P6_CHROME = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:P6_SCREENSHOT_DIR = Join-Path $env:TEMP ('p6-screens-' + [guid]::NewGuid())
node tests/workspace.browser.mjs
Pop-Location
```

See the [P6 integration report](P6_SYSTEM_INTEGRATION_REPORT.md), [final architecture](FINAL_SYSTEM_ARCHITECTURE.md), and [P7 evaluation handoff](P7_EVALUATION_HANDOFF.md).

## Pre-evaluation hardening status

The current working tree includes a restricted Docker testing backend, registered Requests/Click routing and controlled P4 file creation. Complete root pytest: 221 passed, 1 skipped; nested Agent 2: 128 passed; frontend: 3 passed with type checking and production build. A synthetic-provider Click application smoke passed real Docker checks. Live development pilots remain incomplete, and the original historical JSON archives are missing. The [isolated testing report](ISOLATED_TESTING_IMPLEMENTATION_REPORT.md), [development pilot report](FINAL_DEVELOPMENT_PILOT_REPORT.md), [P7 readiness report](P7_READINESS_REPORT.md), and [continuation state](CONTINUATION_STATE.md) record exact evidence and remaining work. No held-out comparison has run.
