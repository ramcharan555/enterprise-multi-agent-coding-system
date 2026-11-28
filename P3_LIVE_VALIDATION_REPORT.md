# P3.1 — Real Knowledge-Grounded Planner Validation

**Run date** 28 November 2026 · **Branch** `main` · **Base commit** `4a80a594f090d10be9d612fa2945318db2044e31` plus the existing uncommitted P3 implementation.

## Outcome

The exact developer request routed to `change_request`. Real Agent 1 and Agent 2 supplied repository and policy evidence to the Planner generation boundary in a preflight. The no-policy check returned `valid=false` with no plan, zero attempts, and zero calls to the generation entry point. The strict live demo exited with code 1 at configuration preflight. No provider call, simulated fallback, or generated `ChangePlan` occurred on that run.

```text
CHANGE_REQUEST: Modify HTTP redirect handling to prevent HTTPS-to-HTTP downgrade redirects while complying with the project's redirect security policy.
```

## Repository and index provenance

- The target is the vendored Requests `2.34.2` source at `repositories/requests`, a tracked directory in the outer project. `git ls-tree HEAD repositories/requests` identified tree `fba2e58c499e2e54f6dcf82c52df27201c2affee`. There is no independent Git checkout in that directory. The saved inventory records upstream commit `8f8b212de8c2129d7954c6cd373762880375620a` as historical metadata. The outer Git tree identifies the actual inspected source.
- The inventory CLI initially failed because `RepositoryInfo` and `GitInfo` were missing and `FileInfo` did not accept the scanner's fields. After restoring those models, a fresh inventory written to the temporary directory matched all 37 saved file records and totals, including 12,032 lines and 419,159 working-tree bytes. The checked-in `data/repository.json` retains the original provenance metadata. Git blobs use different byte sizes for CRLF checkout files.
- Before rebuilding, the old parser reproduced all 485 saved chunks and the graph matched all path-bearing nodes. The vector index held 479 unique IDs, with no orphans. All six unmatched IDs were corrupted class names in `tests/test_requests.py` at lines 2331, 2482, 2516, 2536, 2608 and 2760. Their actual symbols are `TestCaseInsensitiveDict`, `TestMorselToCookieExpires`, `TestMorselToCookieMaxAge`, `TestTimeout`, `RedirectSession`, and `TestPreparingURLs`. Tree-sitter provides UTF-8 byte offsets. The previous parser used those offsets to slice decoded strings, which also dropped many methods, including redirect tests. The reason the older embedding artifact omitted exactly those six malformed IDs could not be established from the artifact. Encoding those malformed entries would have preserved incorrect evidence.
- Parsing and relationship extraction now slice UTF-8 bytes and then decode. I rebuilt chunks and the graph from the unmodified target and re-encoded the resulting chunks using local cached `Salesforce/codet5p-110m-embedding`, cache `main` revision `d9f3a534af4252f04b10cd9f78e05037542d10f6`, with both HF offline flags enabled. The repaired parse produced 716 distinct chunks, with 248 new IDs and 17 retired IDs. A second parse exactly matched the stored records, a second graph build matched all 1,603 nodes and 4,244 edges, and the embedding artifact contains one finite, normalized 256-dimensional vector per chunk in the same order.

## Redirect source and test baseline

`Session` inherits `SessionRedirectMixin.resolve_redirects` at `src/requests/sessions.py:186–307`. The method reads the response target, resolves scheme-relative and relative destinations, assigns the normalized URL at line 245, and then yields a prepared request or sends the next hop at lines 289–301. `Session.send` calls the generator for following redirects at line 804 and to prepare a next request at line 821. `should_strip_auth` at lines 154–184 and `rebuild_auth` at lines 309–332 deal with credentials on a permitted request. Existing code can follow a downgrade while stripping authorization.

Existing cases in `tests/test_requests.py` include `test_auth_is_stripped_on_http_downgrade` at 1921–1931, `test_should_strip_auth_http_downgrade` at 1946–1948, and `test_manual_redirect_with_partial_body_read` at 1988–2005. The first expects a followed downgrade without the authorization header. A policy-driven change needs to revise that integration expectation while retaining the direct auth helper assertion. Additional compatibility coverage includes `test_redirect_history_no_self_reference` at line 220, `test_header_and_body_removal_on_redirect` at line 320, and `test_uppercase_scheme_redirect` at line 1640. These are identifiers observed in source. The vendored Requests suite was outside this Planner preflight.

## Real repository evidence passed to the Planner

The exact natural-language query retrieved `get_redirect_target`, `should_strip_auth`, `rebuild_auth`, redirect tests, and the enclosing mixin, but omitted the exact `resolve_redirects` symbol and downgrade-specific tests in its top 12. I added `--repository-hints` to append verified symbol names to the Agent 1 retrieval query. Routing, Agent 2 and generation still use the exact developer request. No repository-specific keyword rule was added. A preflight captured the real orchestrator's arguments at the Planner boundary without making a provider call. Each of these passages matched the checked-out source text at its reported line range.

| Retrieved symbol | Planner evidence pointer |
| --- | --- |
| `resolve_redirects` | `src/requests/sessions.py:L186-307` |
| `test_auth_is_stripped_on_http_downgrade` | `tests/test_requests.py:L1921-1931` |
| `test_should_strip_auth_http_downgrade` | `tests/test_requests.py:L1946-1948` |
| `test_manual_redirect_with_partial_body_read` | `tests/test_requests.py:L1988-2005` |

## Real policy evidence

I passed the exact developer request to `KnowledgeAgent.ask()` and `get_knowledge_context()`. The probe compared each normalized `rule` and `source` against its original `Evidence` fields. All three matched. The loader returned the original absolute file path. The table displays its repository-relative equivalent for portability. Policy IDs are stable document identifiers. `C1`–`C3` are per-run Planner IDs.

| Run ID | Source section in `demo-corpus/redirect/redirect-security-policy.md` | Excerpt |
| --- | --- | --- |
| `C1` | Transport security (`RS-1`) | “Block any redirect hop from HTTPS to HTTP before the HTTP request is transmitted, even if the host stays the same or the Authorization header would be stripped.” |
| `C2` | Verification requirements (`RS-3`) | “Use deterministic local tests to prove no HTTP request is sent for a blocked HTTPS downgrade, including an HTTPS-to-HTTP hop later in a chain.” |
| `C3` | Backward compatibility (`RS-2`) | “Preserve existing behavior for allowed HTTPS-to-HTTPS, HTTP-to-HTTPS, and HTTP-to-HTTP redirects, including normal relative and scheme-relative target resolution.” |

## Live-model blocker and negative validation

No `MODEL`, supported cloud provider key, or local Ollama command was available at entry. The selected OpenAI example was set for the strict invocation. The local dependency check found neither `langchain` nor `langchain-openai`, and the install attempt returned `No matching distribution found for langchain`. The strict preflight reported the two missing packages and `OPENAI_API_KEY`. No secrets were read out or stored. The current Planner invokes `init_chat_model` and `with_structured_output(ChangePlan)` after both knowledge inputs succeed. Provider schema compatibility and live output remain unverified.

A separate, unmocked call to `create_repository_qa_service().orchestrator.run(...)` with the demo corpus and `MODEL` unset returned 12 actual repository pointers, three sourced constraints, `plan=null`, `valid=false`, and `attempts=0`. It reported `Planner failed: RuntimeError: Set MODEL=provider:model and install its LangChain integration`. This exercised the actual generation entry point through the configuration check and confirmed that the Planner returned both sources in its result envelope.

For the negative case I instantiated the normal repository service with an empty real `KnowledgeAgent` and the real repository toolkit. I confirmed repository search returned evidence and the empty P2 agent returned none. An assertion tripwire was attached to `app.agents.planner.run_planner` to detect entry into generation. The result was `change_request`, `agent=planner`, `plan=null`, `valid=false`, `attempts=0`, and `Change request context gathering failed: RuntimeError: Agent 2 returned no cited enterprise evidence for this request`. The generation tripwire recorded zero calls. It did not produce a model response.

## Commands executed

Run from the repository root. Inventory output was sent to the temporary directory to preserve historical metadata.

```powershell
git status --short --untracked-files=all
git rev-parse HEAD
git ls-tree HEAD repositories/requests
$py = '.\.venv\Scripts\python.exe'
$inventoryPath = Join-Path $env:TEMP 'p31-requests-inventory.json'
& $py -m app.main repositories/requests --output $inventoryPath
& $py -m pip install --disable-pip-version-check --retries 0 --timeout 8 langchain langchain-openai
$env:KNOWLEDGE_CORPUS_DIR = (Resolve-Path 'demo-corpus/redirect').Path
$env:MODEL = 'openai:gpt-4.1-mini'
$request = "CHANGE_REQUEST: Modify HTTP redirect handling to prevent HTTPS-to-HTTP downgrade redirects while complying with the project's redirect security policy."
$hints = 'Session resolve_redirects test_auth_is_stripped_on_http_downgrade test_should_strip_auth_http_downgrade test_manual_redirect_with_partial_body_read'
& $py scripts/demo_planner.py --live --request $request
& $py scripts/demo_planner.py --live --request $request --repository-hints $hints
& $py scripts/demo_planner.py --mock
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $py -m pytest -q -p no:cacheprovider tests/test_parser.py tests/test_relationships.py tests/test_repository.py
& $py -m pytest -q -p no:cacheprovider tests/test_planner.py tests/test_router.py tests/test_orchestrator.py
& $py -m pytest -q -p no:cacheprovider
& $py -m evaluation.run_benchmark
```

Inline Python probes used `RepositoryLoader.load`, `RepositoryIndexer.index`, `CodeGraphBuilder.build`, and `CodeEmbedder.encode` from the project. The rebuild encoded all `build_text()` inputs on CPU with four PyTorch threads, asserted unique IDs and finite 256-dimensional rows, and staged JSON artifacts before replacing the old ones. The equivalent standard rebuild entry points are `python -m app.parser.main repositories/requests`, `python -m app.graph.main data/chunks.json`, and `python -m app.embedding.main data/chunks.json`. Other inline probes compared live `.search()`, `.ask()`, and `get_knowledge_context()` and checked the no-policy failure with the generation tripwire.

The unmocked grounding check can be reproduced after setting the corpus, request, hints and offline flags above:

```powershell
$env:MODEL = ''
@'
import sys
from app.api import create_repository_qa_service

orchestrator = create_repository_qa_service().orchestrator
result = orchestrator.run(sys.argv[1], repository_hints=sys.argv[2])["result"]
print(result["error"], result["attempts"], result["grounding"])
'@ | & $py - $request $hints
```

## Changed files

| File | Reason |
| --- | --- |
| `app/repository/models.py` | Restore manifest models and serialization expected by the inventory entry point. |
| `app/parser/python_parser.py`, `app/parser/relationships.py` | Correct byte slicing for symbols, source and graph relationships. |
| `tests/test_parser.py` | Cover symbol, source, calls and test targets after multibyte text. |
| `app/agents/planner.py`, `app/agents/orchestrator.py` | Pass optional hints to repository retrieval only. The Planner prompt now explicitly asks for exact citations, constraint-linked steps, dependencies, measurable acceptance criteria, and existing and new tests. |
| `tests/test_planner.py` | Verify that the optional hints change the repository query only. |
| `data/chunks.json`, `data/graph.json`, `data/embeddings.json` | Rebuild aligned evidence artifacts from the existing Requests tree. |
| `demo-corpus/redirect/redirect-security-policy.md` | Dedicated project-authored demonstration corpus with transport, compatibility and verification requirements. |
| `scripts/demo_planner.py` | Add strict `--live` and optional `--repository-hints`. Default and `--mock` modes retain their original behavior. |
| `P3_LIVE_VALIDATION_REPORT.md` | Record commands, evidence and remaining work. |

The existing P3 work remains in the dirty checkout. No commit or staging action was performed. The vendored Requests tree did not change.

## Regression and validation results

| Check | Observed result |
| --- | --- |
| Parser, relationships and repository tests | 12 passed |
| Targeted Planner, router and orchestrator suite | 32 passed, including the new retrieval-hints test |
| Full default root suite | 97 passed. One existing Starlette `TestClient`/httpx deprecation warning. |
| Existing 80-case repository Q&A benchmark | Symbol hit, file hit, intent accuracy, citation validity and citation presence all `1.000`, missing citation rate `0.000`. This is the Q&A path with actual local retrieval and the default mock answerer. |
| Explicit fixture demo | Exit `0`, `VALID`, printed `SIMULATED DEMO`. Confirms the existing fixture path. |
| Strict live demo | Exit `1`, configuration incomplete. No fixture output. |
| Real corpus removed | Invalid, zero generation attempts and zero generation entry calls. |

## Next live run and P4 readiness

P3.1 has real retrieval and failure-path evidence. It is awaiting a real structured-output plan and review before the P4 handoff. In a PowerShell session with access to the package index, run the following from the root. Choose a structured-output model available to the account. The credential prompt input is masked and populates only the current process environment.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install langchain langchain-openai
$env:KNOWLEDGE_CORPUS_DIR = (Resolve-Path 'demo-corpus/redirect').Path
$env:MODEL = 'openai:gpt-4.1-mini'
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'OpenAI API key' -AsSecureString)).Password
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$request = "CHANGE_REQUEST: Modify HTTP redirect handling to prevent HTTPS-to-HTTP downgrade redirects while complying with the project's redirect security policy."
$hints = 'Session resolve_redirects test_auth_is_stripped_on_http_downgrade test_should_strip_auth_http_downgrade test_manual_redirect_with_partial_body_read'
try {
    & $py scripts/demo_planner.py --live --request $request --repository-hints $hints
    if ($LASTEXITCODE -ne 0) { throw "Live Planner exited with status $LASTEXITCODE." }
} finally {
    Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
}
```

Save the live `ChangePlan` and review actual paths, symbols and exact line pointers, policy IDs on steps, step ordering and dependencies, substantive acceptance criteria, and named existing and proposed tests. Record the validity result and generation attempt count. The current deterministic validator checks grounding and structure. A human review must determine whether the proposed work addresses the policy and preserves allowed redirects.
