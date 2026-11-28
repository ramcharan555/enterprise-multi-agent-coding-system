# P3 Cloudflare Workers AI integration

**Inspected** 28 November 2026 · **Base revision** `4a80a594f090d10be9d612fa2945318db2044e31` plus the existing uncommitted P1–P3 work. **Status** Provider implemented and mock-transport-verified. Account credentials are required for the remote run.

## Provider and structured output

`app.llm.config.create_chat_model()` selects the provider for the existing Planner. The default selection is `cloudflare:@cf/google/gemma-4-26b-a4b-it`. Override `MODEL` to select another Workers AI model, including `cloudflare:@cf/meta/llama-3.3-70b-instruct-fp8-fast`. Other providers still use the existing LangChain `init_chat_model` path. The orchestrator still gathers both knowledge inputs before Planner generation.

`CloudflareChat` wraps the installed `langchain-openai` `ChatOpenAI` client. It sends a Bearer-authenticated, nonstreaming request to the account's `/ai/v1/chat/completions`. `CLOUDFLARE_TIMEOUT_SECONDS` defaults to 120 seconds, and `CLOUDFLARE_BASE_URL` can select a trusted HTTPS gateway. SDK retries are disabled for this provider. Response usage, if present, is stored per call as input, output and total token counts. Latency measures the synchronous provider call in milliseconds. The smoke test uses the same adapter and reports the selected model and metrics without printing response text or credentials. Cloudflare documents a Workers AI token and Account ID, and requires Workers AI Read and Edit on custom-created tokens. [Compatible API](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/) · [REST setup](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)

Cloudflare documents Gemma 4 reasoning and function calling, and its JSON Mode support list includes the alternate Llama model. Gemma 4 is absent from that support list. I use the same schema-in-prompt and local validation path for both to avoid depending on unverified strict-schema or tool-call behavior. The adapter uses final message text, discards separate reasoning and explicit leading `<think>` blocks, and accepts a JSON object or a single JSON fence. It rejects length-truncated, malformed, and schema-invalid responses. The Planner gives format or grounding feedback and makes at most three total Cloudflare generation attempts. HTTP and network errors produce controlled messages without echoing the provider body and end the run. [Gemma 4](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/) · [JSON Mode](https://developers.cloudflare.com/workers-ai/features/json-mode/)

## Repository and knowledge evidence

The existing `repositories/requests` index still has 716 chunks and 716 vectors in identical ID order. I did not rebuild the index or edit the vendored target. An unmocked orchestrator preflight ran with the exact developer request, the specified repository hints, the real repository toolkit, and the existing demonstration corpus. It returned the following evidence, followed by an explicit missing-credentials error at zero generation attempts.

| Repository symbol | Exact evidence pointer |
| --- | --- |
| `resolve_redirects` | `src/requests/sessions.py:L186-307` |
| `test_auth_is_stripped_on_http_downgrade` | `tests/test_requests.py:L1921-1931` |
| `test_should_strip_auth_http_downgrade` | `tests/test_requests.py:L1946-1948` |
| `test_manual_redirect_with_partial_body_read` | `tests/test_requests.py:L1988-2005` |

The original source for all three constraints was `demo-corpus/redirect/redirect-security-policy.md`. The run mapped `C1` to `RS-1` transport security, `C2` to `RS-3` deterministic verification, and `C3` to `RS-2` backward compatibility. An automated test verified missing cited policy evidence returns invalid at zero attempts and sends zero requests to the Cloudflare transport.

## Files and dependencies

| File | Change |
| --- | --- |
| `app/llm/config.py` | Repository-local dotenv loading with shell precedence, default model selection, and existing LangChain model initialization. |
| `app/llm/cloudflare.py` | Reusable credential configuration, request/error handling, final JSON parsing and call metrics. |
| `app/agents/planner.py` | Shared model factory, bounded repair for response-format and schema failures, safe typed-plan serialization, and Cloudflare metadata. |
| `app/api.py` | Load local configuration before creating the corpus-backed service. |
| `scripts/demo_planner.py` | Cloudflare preflight and metrics. Optional `--output` saves a valid strict live result with sanitized sources and validation metadata. |
| `scripts/test_cloudflare_connection.py` | Separate minimal real inference command. |
| `tests/test_cloudflare.py` | Mock HTTP transport coverage using the installed ChatOpenAI client, plus strict CLI, dotenv and legacy-provider tests. |
| `.env.example`, `.gitignore`, `README.md`, `requirements.txt` | Configuration template, local-secret exclusions, setup instructions and dependency declarations. |
| `P3_CLOUDFLARE_INTEGRATION_REPORT.md` | Implementation and validation record. |

The project venv already had `langchain-openai==1.8.5`, `langchain==1.5.2`, and `httpx==0.28.1`. I installed `python-dotenv==1.2.4`. `requirements.txt` declares `langchain-openai`, `httpx`, and `python-dotenv`. Other LangChain provider packages remain optional. Git ignored `.env`, `.env.local`, and `P3_LIVE_OUTPUT.json`; `.env.example` contains blank credential placeholders only.

## Actual execution results

- The low-cost smoke command exited `1` because both credential variables were missing. No inference request was sent.
- The strict `--live` command exited `1` at Cloudflare credential preflight. There was no fixture fallback or live plan. `P3_LIVE_OUTPUT.json` was not created.
- The separate unmocked retrieval preflight verified the evidence above. It reached provider configuration and stopped with `plan=null`, `valid=false`, zero attempts, and both evidence sources present in the Planner result.
- The targeted automated suite passed **50 tests**. It covered default and alternative models, request path, timeout, usage, environment precedence, authentication and provider errors, credential redaction, JSON/schema/truncation repairs, missing knowledge, and strict live artifact handling with mocked HTTP.
- The full root suite passed **115 tests** in 85.06 seconds using cached CodeT5+ in offline mode. The targeted run is included in that suite.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install python-dotenv
& $py -m pytest -q -p no:cacheprovider tests/test_cloudflare.py tests/test_planner.py tests/test_router.py tests/test_orchestrator.py
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& $py -m pytest -q -p no:cacheprovider
```

## Configure credentials and run locally

From the repository root, install `requirements.txt` into the existing project venv. On a fresh machine, follow the README for the repository-retrieval dependencies and CodeT5+ cache. The masked prompt puts the token in the current shell's environment for child processes. Alternatively, copy `.env.example` to `.env` and edit it locally. Shell values take precedence. Treat any endpoint override as a trusted token recipient.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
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

This will save one successful run to a new, Git-ignored `P3_LIVE_OUTPUT.json`. The live attempt in this session used the two script invocations above with the model/corpus/request/hints configured and credential variables absent. Remote latency, token usage, compatibility of the live model response, and any actual `ChangePlan` remain unmeasured.

## P4 readiness and review criteria

P3 is ready for credentialed validation. P4 should wait for a real plan that passes the structural validator and a substantive policy review. Check that `RS-1` addresses every resolved downgrade hop before sending or exposing a prepared request. Check that `RS-2` preserves allowed redirects, URL resolution and no-follow behavior. Check that `RS-3` calls for deterministic tests proving no insecure dispatch plus compatibility coverage and reconciliation with the existing downgrade integration test. Review the affected files and symbols, exact citations, constraint IDs, dependencies, acceptance criteria, and existing and proposed tests. The validator checks structure and reference coverage. A reviewer must determine whether the plan actually addresses the requirements.
