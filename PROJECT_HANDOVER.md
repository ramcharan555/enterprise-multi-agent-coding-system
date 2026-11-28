# Adaptive Enterprise Multi-Agent Coding System

## P3.5 architecture update

The current project can opt into an adaptive, read-only handoff workflow. The
design principle is **AI understands → AI plans when necessary → AI implements →
AI validates → AI escalates when necessary.** Verified local changes can skip
the Planner. Complex changes use the existing Planner and required review.
Unresolved evidence, policy, validation or authorization issues produce a
specific human escalation. The adaptive handoff can authorize preparation of an
isolated patch in a future milestone. P4 Coding and P5 Testing remain planned.
The historical mid-evaluation and original P3 accounts below retain their
original scope. See [P3.5 architecture and results](P3_ADAPTIVE_ORCHESTRATION_REPORT.md)
and the [downstream contract](P4_HANDOFF_CONTRACT.md).

**A Knowledge-Grounded Multi-Agent Workflow for Enterprise Software Development**  
B.Tech Computer Science and Engineering final-year project. Repository `enterprise-multi-agent-coding-system`. Inspected 28 November 2026 on `main` at `4a80a594f090d10be9d612fa2945318db2044e31` plus uncommitted P3 changes. The commit alone does not contain the implementation described here. See the working-tree inventory below.

## Research direction and original objectives

The 15-slide `Adaptive_Enterprise_Multi-Agent_Coding_System_Updated.pptx.pdf` is the pre-P3 mid-project evaluation. The research question on slide 4 is how to build a knowledge-grounded multi-agent coding system that uses enterprise documentation and repository knowledge to plan, generate, and test software changes while keeping a human developer in control of the final changes.

- **Motivation and gap, slides 2–3.** A generic coding prompt may lack organizational architecture, coding standards and engineering rules, internal APIs, repository structure, implementation patterns, and validation requirements. Architecture-inconsistent changes can add rework, review overhead, and production risk. Repository-aware tools see code, and enterprise document systems see policy and architecture. The project's direction is **Enterprise Knowledge + Repository Knowledge + Specialized Agents + Validation**.
- **Objectives and assumptions, slide 4.** Start with a developer request, repository, and enterprise documentation. Retrieve knowledge, plan, code, and test, then present proposed software changes and test results for human approval. Address limited context windows and cross-file dependencies while respecting enterprise rules. Assume source-parseable Python, retrievable structured or unstructured text, human review before committing, and assessment via existing and generated tests.
- **Related work as positioned on slide 5.** Repository-Aware Code Systems include AutoCodeRover, A³-CodGen, CATCODER, and Code Graph Model. LLM Software-Engineering Agents include SWE-agent, CodeAgent, Agentless, and OpenHands. Enterprise Knowledge RAG includes RAG4Tickets and RAGVA. These are the presentation's representative works and framing. The B.Tech contribution is the combination of repository graph RAG, enterprise documentation, specialized agents, testing, and human supervision. Standard RAG, structured outputs, and multi-agent workflow patterns are established techniques.
- **Design principle, slide 15.** **AI proposes → AI validates → Human decides.** The final system should submit an evidence-linked patch and test report to the developer for approval.

## Progress Since Mid-Project Evaluation

| Mid-evaluation baseline | Current checkout |
| --- | --- |
| Slide 6 proposed Documentation Agent and Repository RAG feeding Planner, Coding, Testing, and Human Approval. Slide 10 showed P1 and P2 as implemented and integrated, with the later stages still pending. | The root `change_request` branch collects P1 repository results and calls the nested P2 `KnowledgeAgent` before model invocation. P3 can now return a structured, validated `ChangePlan` through `AgentOrchestrator.run` and the terminal demo. |
| Slide 7 described AST/Tree-sitter parsing, code relationships, hybrid retrieval, graph expansion, and file/symbol/line evidence. Slide 8 described project-relevant architecture, requirements, guidelines, standards, security, governance, and engineering principles retrieved from enterprise documents. | P3 takes repository search excerpts and exact evidence pointers, plus original P2 evidence text and source mapped to per-run `C<n>` IDs. The current P3 path uses the searcher's graph expansion and graph metadata. The more elaborate Q&A context assembly is a separate call path. |
| Slide 9 described a deterministic `CODE`/`KNOWLEDGE`/`BOTH` decision with 30 code terms and 17 knowledge terms. Slides 11–12 reported 180/180 routed and executed successfully, plus 83 passing automated tests. | The root router adds `change_request` ahead of the existing Q&A intent checks. A separate nested router still exposes the three historical names, using the smaller vocabularies documented below. The exact historical harness and its logs were not located. Current root tests passed 95/95, including 12 Planner tests, and the nested route tests passed 9/9. |
| Slide 13 highlighted context relevance and size, combining the two sources, reproducibility, benchmark scope, and missing downstream stages. | Structured evidence and deterministic validation make the P1/P2 handoff inspectable. Planner retries are bounded. Live model execution, a configured real enterprise corpus, and Planner quality measurement remain pending. Dependencies and index provenance still affect reproducibility. |
| Slide 14 placed P3 next, followed by P4 Coding Agent, P5 Testing Agent, and P6 Human Approval + Web UI + Final Evaluation. | P3 is implemented and fixture-verified. P4 should consume a valid plan and produce a scoped diff. P5 should evaluate that diff against existing and generated tests. P6 should display the evidence, plan, diff, and test results for human approval and measure the full workflow. |

P3 advances the original objectives by making the retrieved knowledge actionable. It associates affected files with evidence, organizes dependencies between implementation steps, links steps to cited enterprise evidence, and requires acceptance criteria. The deterministic validator checks reference integrity and plan structure. The original 180 cases measured routing, agent selection, and workflow execution for the knowledge layer. Planning quality and code correctness require separate experiments.

## Current system architecture

```mermaid
flowchart TD
    D[Developer request] --> R[Root QueryRouter]
    R -->|Repository Q&A intents| Q[RepositoryQAService answer path]
    Q --> A[Agent 1 repository search]
    A -->|Search hits| Q
    Q --> QA[ContextBuilder, CodeAnswerer and citation checks]
    R -->|change_request| O[AgentOrchestrator]
    O --> A
    O --> K[Agent 2 KnowledgeAgent]
    Repo[Python repository] --> Index[Chunks, graph and embeddings JSON]
    Index --> A
    Docs[Configured enterprise documents] --> Ingest[Loaders, sections and chunks]
    Ingest --> K
    A -->|File and line evidence| P[Planner structured generation]
    K -->|Cited text and source| P
    P --> V[Deterministic plan validation]
    V -->|Validation feedback, up to two repairs| P
    V -->|Validated plan| Out[Orchestrator result and terminal demo]
    V -->|Exhausted or failed| Fail[Invalid status and error details]
    Out -.-> C[P4 Coding Agent, planned]
    C -.-> T[P5 Testing Agent, planned]
    T -.-> H[P6 Human Approval, planned]
    U[P6 Web UI, planned] -.-> H
```

In the root runtime the same router serves two paths. A repository question goes through Agent 1 retrieval, context assembly, and the Q&A answerer. A change request goes through the root orchestrator, which runs repository search followed by Agent 2 retrieval. It forwards code excerpts, graph-derived metadata, and cited document text to P3. Model output is parsed into a `ChangePlan`, checked, and returned along with validity, attempts, and grounding. Missing evidence from either agent stops generation. The terminal demo reads this result directly. The root HTTP endpoint uses the Q&A response shape even for a change request, so the Planner result itself is currently accessible via the Python orchestrator and demo.

There is also a nested `MultiAgentService` for `CODE`/`KNOWLEDGE`/`BOTH` with its own `.query()` contracts and synthesizer. The root P3 path uses the nested knowledge implementation via `.ask()` and does not invoke that service.

## Repository map

```text
README.md, requirements.txt, pytest.ini
app/
  main.py, api.py
  repository/            scanner.py, loader.py, git.py, models.py
  parser/                main.py, indexer.py, python_parser.py, relationships.py, models.py
  graph/                 main.py, builder.py
  embedding/             main.py, encoder.py
  retrieval/             search.py, searcher.py, context.py, context_builder.py,
                         assembler.py, query_encoder.py, main.py
  agents/                orchestrator.py, planner.py, knowledge_adapter.py,
                         toolkit.py, base.py, factory.py, locator.py, explainer.py,
                         dependency.py, debugger.py, tools/
  query/router.py
  llm/                   answerer.py, client.py, prompts.py, evidence.py
agent-2-workspace/our-agent-2/
  app/knowledge/         agent/, loaders/, models/, parsers/, chunking/, retrieval/,
                         ingestion.py, enterprise/, llm/, persistence/,
                         integrations/llamaindex/, api/, evaluation/, health/,
                         cache/, observability/, relationships/, security/, reasoning/
  app/orchestrator/      orchestrator.py, service.py, synthesizer.py
  app/integration/       agent_context.py, multi_agent_context.py
  app/observability/     tracing.py
  tests/                 phase, loader, retrieval, agent and integration tests
data/                    repository.json, chunks.json, graph.json, embeddings.json
evaluation/              dataset.py, runner.py, run_benchmark.py
repositories/requests/   vendored Requests source, docs, tests, LICENSE and NOTICE
scripts/demo_planner.py
tests/                   root tests for API, evaluation, retrieval, agents and Planner
```

| Path or module | Function and status |
| --- | --- |
| `app/main.py`, `app/repository/*` | `RepositoryLoader`, `scan_repository`, `get_git_info`, and repository models produce a source inventory independent of the parser. |
| `app/parser/*`, `app/graph/*`, `app/embedding/*` | Python index builder, relationship graph and CodeT5+ vector pipeline. Each has a module CLI. |
| `app/retrieval/search.py` / `searcher.py` | `HybridRetriever` ranks raw candidates. `CodeRetriever` wraps it for the API and Planner. The standalone `retrieval/main.py` uses `QueryEncoder` and `HybridRetriever` directly. |
| `app/retrieval/context.py`, `context_builder.py`, `assembler.py` | `GraphContextExpander`, `ContextBuilder`, and `ContextAssembler` add or format related source for Q&A. Planner uses the search wrapper directly. |
| `app/agents/{locator,explainer,debugger,dependency}.py` | `BaseAgent` subclasses wrap toolkit retrieval for the four root Q&A intents. `AgentToolkit` exposes search, symbol lookup, and graph traversal. `factory.py` is a parallel factory helper. The active orchestrator constructs the four agents directly. `tools/context_retrieval.py` is a convenience wrapper outside the main P3 call path. |
| `app/api.py`, `app/llm/*` | FastAPI entry point and Q&A service. `CodeAnswerer` packages prompt and evidence, `LLMClient` defines the interface, and the default `MockLLMClient` emits canned text and up to three evidence IDs. |
| `app/agents/{orchestrator,planner,knowledge_adapter}.py` | Active change-request orchestration, schema and validation, and nested knowledge/corpus integration. |
| `agent-2-workspace/our-agent-2/app/knowledge/*` | Active P2 ingestion/retrieval/answer components and separately tested advanced modules. See P2 below for runtime boundaries. |
| `agent-2-workspace/our-agent-2/app/orchestrator/*`, `app/integration/*` within that workspace | Separate older integration interfaces and synthesis/context helpers. Their `app` package name overlaps the root name. |
| `evaluation/*`, `tests/*`, nested `tests/*` | Current repository Q&A benchmark and regression suites. `pytest.ini` limits default root collection to `tests`. Run nested tests from their workspace. |
| `data/*` and `repositories/requests/*` | Checked-in index snapshots and example Python target. The vendored tests belong to Requests. Its documentation can act as public sample input after deliberate selection and configuration. |

## P1 — Repository RAG Agent / Repository Intelligence

1. **Inventory.** `RepositoryLoader.load(repository_path: str) -> RepositoryInfo` resolves the directory and combines `scan_repository(Path) -> list[FileInfo]` with Git metadata. The scanner uses PathSpec for root `.gitignore`, excludes common generated directories and binary extensions, and records path, language, size, and lines. It recognizes Python, Java, JS/JSX, TS/TSX, Go, Rust, C/C++, C#, Ruby, PHP, Kotlin, Swift, and Scala for inventory. Structural indexing is Python-only.
2. **Parse and chunk.** `RepositoryIndexer.index(repository_path: str)` scans `*.py` and skips a small hardcoded directory set. It does not reuse the scanner's full ignore policy. `PythonParser.parse_file(file_path: Path, relative_path: str)` uses the Tree-sitter Python grammar and emits structural class, function, and method `CodeChunk`s. Serialization includes ID, type, name, POSIX path, start/end line, source, parent/children, imports, calls, inheritance, test target hints, parameter types, and return type. IDs use file, line, and symbol name. `RelationshipExtractor` derives syntax-level relations. Whole symbol chunks may overlap because a class contains its methods. Test and call relationships are lexical approximations.
3. **Graph.** `CodeGraphBuilder.build(chunks)` returns a NetworkX `DiGraph`, and `.save(output_path)` writes node-link JSON. Structural nodes carry type, name, file and line fields, and unresolved relationship targets can become bare nodes. Persisted edge types supported by the builder are `DEFINED_IN`, `IMPORTS`, `INHERITS_FROM`, `CALLS`, and `TESTS`. `USES_TYPE` is synthesized in Q&A context from annotations and matching definitions. The checked-in graph contains 1,782 nodes and 2,763 edges with `CALLS`, `DEFINED_IN`, `INHERITS_FROM`, and `IMPORTS`. The builder and test fixtures exercise `TESTS`, but it has no edges in this artifact. A `DiGraph` has one edge per ordered node pair.
4. **Embeddings.** `embedding/main.py:build_text(chunk)` includes location, symbol/type metadata, relationships, and source. `CodeEmbedder.encode(texts)` uses Hugging Face `Salesforce/codet5p-110m-embedding` in PyTorch, on CUDA when available or CPU otherwise, with 512-token truncation and normalized 256-dimensional vectors. `QueryEncoder.encode(text)` supports the standalone retrieval CLI. Both initialize with `trust_remote_code=True`.
5. **Search.** `CodeRetriever(embeddings_path=..., chunks_path=...).search(query: str, top_k: int = 5)` loads artifacts, encodes the query, and creates a `HybridRetriever` with the default graph per search. `HybridRetriever.search(query_vector, query, vector_top_k=10, top_k=5)` uses normalized NumPy inner products, lexical symbol matches and aliases, chunk-ID merge, at most five one-hop neighbors per candidate, and deterministic score bonuses for source/type/symbol. The wrapper supplies `max(top_k * 4, 20)` vector candidates. Exact symbol mention gives 0.50 plus a 0.25 bonus, overlap gives 0.10 per word, and test files get a 0.15 penalty. Lexical matches can raise candidate scores to 1.0. `expand_graph()` relabels seed origins `vector`, which bypasses the intended `lexical` label and 0.80 bonus on the active path. Neighbor selection truncates a set without sorting. Aliases such as `send`, `post`, `get`, and `request` reflect the Requests target.
6. **Evidence and public interfaces.** A search hit has `score`, `chunk_id`, `chunk_type`, `name`, `file_path`, `start_line`, `end_line`, `source`, `parameter_types`, `return_type`, `vector_score`, `symbol_score`, `retrieval_source`, and `type_definitions`. `RepositorySearchTool.run(query, top_k=5)` delegates to the wrapper. Q&A uses `ContextBuilder.build(retrieval_results, max_chunks=12, max_neighbors=5, include_types=True, include_tests=True)`, `GraphContextExpander`, and `ContextAssembler` to rank/deduplicate and include related locations, types, and tests. `CodeAnswerer.answer(query, context)` assigns `[E<n>]` citations through `build_evidence`/`validate_citations`. Citation validation checks known IDs and tracks absence separately from invalid IDs. It does not assess whether the evidence supports each claim.

JSON artifacts are local and loaded from root-relative defaults. `data/repository.json` inventories 37 Python files, `data/chunks.json` has 485 chunks across 29 paths, and `data/embeddings.json` has 479 vectors. Comparing IDs found that the graph's path-bearing nodes match all 485 chunk IDs, while the vector artifact omits six of those chunks. Rerun the indexing steps together when switching repository snapshots. `ContextAssembler` defaults to `repositories/requests`, and `CodeRetriever.search` hardcodes `data/graph.json`. Direct reuse with another repository requires aligned paths and artifacts. P3 regards graph paths as its file inventory, so files without indexed symbols can be absent.

## P2 — Enterprise Knowledge Agent / Documentation Agent

The runtime implementation is under `agent-2-workspace/our-agent-2/app/knowledge/`. Root `app/agents/knowledge_adapter.py:create_knowledge_agent(corpus_dir: str | Path | None = None)` appends the nested `app` directory to root `app.__path__` and imports `app.knowledge.*`. It creates `KnowledgeAgent(HashEmbeddingProvider())`. An explicit directory takes priority over `KNOWLEDGE_CORPUS_DIR`. Directory walk is recursive and sorted, extensions are case-insensitive, supported files are loaded individually, and collected chunks are inserted into the in-memory index. Loader package exports are now lazy so Markdown/text ingestion avoids imports of optional parsers.

| Component under `app/knowledge/` | Current behavior |
| --- | --- |
| `loaders/{text,pdf,docx,html}_loader.py` | Each loader has `load(path: Path) -> Document`. Text handles `.md`, `.markdown`, `.txt`, `.rst`. PDF uses `pypdf` text extraction, DOCX uses `python-docx` paragraphs, and HTML/HTM uses Beautiful Soup. Filename heuristics infer document types. `ingestion.py:DocumentIngestionPipeline.ingest(path)` is a separate nested entry point whose imports require the optional loader libraries. The root adapter selects a loader directly. |
| `parsers/section_parser.py`, `chunking/chunker.py`, `models/` | `MarkdownSectionParser.parse(content) -> list[DocumentSection]` groups by Markdown headings. `DocumentChunker(max_characters=1200, overlap=150).chunk(document, sections) -> list[DocumentChunk]` slices each section and retains source, title, section, type, and indexes. Heading structure depends on the input text preserved by each loader. |
| `retrieval/{embeddings,vector_index,keyword,hybrid}.py` | Deterministic 128-dimensional character-position `HashEmbeddingProvider` for lightweight development, in-memory cosine search, and keyword substring counts across title, section, and content. Hybrid search uses `max(top_k * 2, 10)` candidates per branch and sums reciprocal ranks `1/rank`; the query defaults to five results. There is no production semantic embedding or relevance gate configured in the root path. |
| `agent/knowledge_agent.py`, `retrieval/evidence.py`, `agent/{answer,context,citations,confidence}.py` | `KnowledgeAgent(embedding_provider, llm_provider=None)`, `add_document_chunks(chunks)`, and `ask(question: str, top_k: int = 5) -> KnowledgeAgentResponse`. Output has `answer: Answer`, `evidence: list[Evidence]`, `citations: list[str]`. `Evidence` contains `chunk_id`, `document_id`, `source`, `title`, `section`, `content`, `score`. The root adapter uses the default extractive answer generator. P3 consumes `evidence`, independently of answer text or formatted citations. |
| `enterprise/`, `retrieval/{pipeline,query_expansion,reranker,diversity}.py` | Separate implementations for scope and metadata filters, source priority/authority, conflict detection, expansion and reranking. The root adapter creates the basic hybrid `KnowledgeAgent` and does not wire these layers. |
| `integrations/llamaindex/adapter.py`, `persistence/index_store.py`, `llm/{generator,provider,prompt}.py` | Optional LlamaIndex adapter and persistence helpers, plus an optional `LLMProvider` interface and prompt generation. The root P2 path builds an in-memory index at service initialization and does not persist it. |
| `cache/`, `health/`, `observability/`, `relationships/`, `security/` | Supporting cache, checks, metrics/traces, document relations, and access/path helpers. They do not establish a security or governance boundary for root P3. |
| `api/app.py`, `api/routes.py` | Standalone `GET /health` and `POST /knowledge/query` with `{query}`. The default route factory creates an empty agent per call, and a dataclass response is converted to a string by the fallback branch. Use configured `.ask()` through the root adapter for evidence-rich Planner integration. |

The root Planner adapter accepts `KnowledgeAgentResponse` or dictionary-shaped results. `get_knowledge_context(request, agent)` calls `.ask(request)`, keeps items with both `content` and `source`, and returns records such as `{"id":"C1","rule":"<original chunk>","source":"<original loader source>"}`. The source string is preserved verbatim. The `Evidence.section` field is separate and is not copied into P3's constraint records unless represented in the source already. IDs depend on retrieval order and may skip numbers when items are filtered. This maps retrieved excerpts to planning constraints. It does not extract normative clauses or resolve conflicting policies.

No enterprise corpus is bundled for the live Planner workflow. The Requests docs and test fixtures are available as public examples. An unset directory creates an empty knowledge agent. A bad directory, unsupported-only or empty content, and loader errors can stop service setup. A missing agent or response without cited excerpts stops change-request generation explicitly. The temporary Markdown corpus test exercises real ingestion and retrieval plus source retention. It is fixture data.

## Deterministic routing, orchestration, and API

Root `QueryRouter.route(query: str) -> QueryIntent` returns `intent`, original `query`, and a fixed `confidence`. It lowercases and strips text, then applies first-match regex priority:

| Root intent | Example | Handling |
| --- | --- | --- |
| `unknown` | Empty/whitespace | `0.0`; no agent. HTTP input validation rejects empty queries. |
| `change_request` | `CHANGE_REQUEST: Add an allowlist` or `Implement retries following enterprise requirements` | `0.9`; runs P1, P2, then P3. Matches case-insensitive prefix, explicit planning phrases (`change request`, `plan this change`, `plan an implementation`), or an edit verb combined with `following`, `comply`, `compliance`, `policy`/`policies`, `security requirements`, or `enterprise requirements`. |
| `location` | `Where is HTTPAdapter defined?` | `0.95`; `LocatorAgent` provides `results` from Agent 1. |
| `dependency` | `What calls Session.send?` | `0.95`; `DependencyAgent` supplies `context` from Agent 1 when absent. |
| `debugging` | `Why does this request fail?` | `0.9`; `DebuggerAgent` supplies context. |
| `coding` | `Add a retry helper` | `0.9`; intent only. No P4 handler. Q&A falls back to Agent 1 retrieval. |
| `explanation` | `Explain redirects` | `0.9`; `ExplainerAgent` supplies context. |
| `general` | `Hello` | `0.5`; no special agent. Q&A falls back to Agent 1 retrieval. |

`AgentOrchestrator(router, toolkit=None, repository_search=None, knowledge_agent=None, planner_model=None).run(query, context=None)` returns `{agent, intent, query, context, result}`. The older `repository_search` parameter is a compatibility alias assigned as the toolkit when `toolkit` is missing. Q&A agents can return empty or supplied context without a toolkit. On a change request the orchestrator gets repository context, then knowledge context, then invokes the Planner. A context exception yields `result` with `plan=None`, `valid=False`, `validation_errors=[]`, `attempts=0`, and a `Change request context gathering failed` error. This wrapper omits `grounding` and `limitations` on that early path. `run_planner` reports its own failures. Q&A calls outside the Planner branch can propagate retrieval failures.

The nested `app/orchestrator/orchestrator.py` uses lowercased substring matching. Its code terms are `code`, `function`, `class`, `bug`, `error`, `implement`, `modify`, `fix`, `python`, `api`. Its knowledge terms are `architecture`, `documentation`, `document`, `adr`, `guideline`, `policy`, `requirement`, `standard`. Both sets hit → `both`; code only → `code`; knowledge only or no hits → `knowledge`; blank raises. Example queries are “Find the authentication function”, “What is the security policy?”, and “How does the authentication code follow the security policy?” respectively. `Orchestrator.execute(query, code_agent=None, knowledge_agent=None)` calls selected agents sequentially using `.query(query)` and returns `{query, route, code, knowledge}` with unselected slots `None`. Missing required agent raises. `MultiAgentService.query(query)` expects each agent result as a dictionary with `answer` and `evidence`, then returns `{query, answer, route, sources}` with unique sources. Wrappers would be needed to plug the current root Q&A API and `KnowledgeAgent.ask()` directly into that legacy contract. Its three routes continue to pass nine tests. The exact archived 180 cases cannot be checked against either router without the historical dataset. The root router uses different route labels, so the original expectations cannot be applied directly to it.

`app/api.py:create_repository_qa_service(llm_client=None, knowledge_agent=None, planner_model=None)` constructs `CodeRetriever`, context builder and toolkit, then P2, the root orchestrator and the answerer. The default service is lazy-cached. `POST /api/v1/questions` accepts `query` (1–4,000 characters after stripping), `top_k` (1–20, default 5), and `max_context_chunks` (1–50, default 12). Its `RepositoryAnswer` supplies query, intent, agent, answer, sources, context, evidence, citations, and citation validation. For `change_request`, the service invokes the orchestrator, then searches/falls back and generates a Q&A response because the plan result has no retrieval `results`/`context` field. A client can see the route and agent but receives neither `ChangePlan` nor the Planner's failure status in the HTTP response. Sending a change request to this HTTP endpoint can still invoke the configured model. Use the orchestrator/demonstration to exercise P3.

## P3 — Planner Agent

### Data flow and contract

- `get_code_context(request: str, toolkit=None) -> dict[str, Any]` calls `toolkit.repository_search.run(request, top_k=12)`. It builds `summary` from each hit as `path:Lstart-end symbol: source`, collects exact pointers in `evidence`, and builds `files`, `symbols`, `symbol_files`, and `file_lines` from retriever graph/chunk metadata. The normal root retriever exposes no `graph_nodes`, so the helper reads `data/graph.json` unless the retriever supplies a path. `file_lines` uses max indexed chunk end per graph path. Backslashes in retrieved paths are normalized to `/`. Missing tools or no search hits raise. Graph read problems can leave the grounding inventory empty even if retrieval succeeded.
- `get_knowledge_context(request, agent)` supplies `[{id, rule, source}, ...]` as described in P2. The original request string, including an explicit prefix if provided, is sent to both retrieval paths.
- `run_planner(request: str, *, code_context=None, constraints=None, model=None, max_repairs: int=2) -> dict[str, Any]` is the generation interface. Pass real or injected contexts explicitly when calling it directly. Its fallback context helper calls have no toolkit or knowledge agent and therefore fail without those inputs. The orchestrator supplies both contexts in normal use.
- `model.with_structured_output(ChangePlan).invoke(prompt)` returns a Pydantic instance or mapping. When `model` is omitted, `langchain.chat_models.init_chat_model` uses `MODEL=provider:model`, temperature `0`, timeout `120`, and provider `max_retries=2`. This provider retry option is independent of Planner repair attempts. The prompt requests a plan without code and includes the original request, repository excerpts, sorted known files/symbols, cited constraints, and previous validation errors with suggested corrections when present.
- Result fields are `plan` (serialized, or null initially), `valid`, `validation_errors`, `limitations`, `attempts`, `error`, and `grounding` (`code_evidence` pointers and `constraints`, or null when unavailable). Invalid structured plans are regenerated using validator feedback. `max_repairs` is clamped to 0–2, for one initial attempt and up to two repairs. Validity stops the loop. Exhaustion returns the last invalid plan with errors and `error=None`. Model/structured-output exceptions stop the loop and return invalid with an error. The exception handler intends to include any previous plan, but its `.model_dump()` call can itself fail if the most recent result is an invalid raw mapping that failed coercion. The orchestrator catches such escaped exceptions in its broader error wrapper.

### ChangePlan schema

| Model | Required fields | Fields defaulting to empty lists |
| --- | --- | --- |
| `ChangePlan` | `task_summary: str`, `affected_files: list[AffectedFile]`, `steps: list[PlanStep]` (1–10), `tests: TestPlan` | `assumptions`, `open_questions`, `risks` (all `list[str]`) |
| `AffectedFile` | `path: str`, `action: Literal["modify", "create"]`, `reason: str` | `symbols`, `evidence` (both `list[str]`) |
| `PlanStep` | `id: str`, `description: str`, `acceptance_criteria: str` | `files`, `depends_on`, `constraint_ids` (all `list[str]`) |
| `TestPlan` | None | `existing_to_run`, `new_to_add` (both `list[str]`) |

Example shape from the simulated authentication demo:

```json
{
  "task_summary": "Add a request limit",
  "assumptions": [],
  "open_questions": [],
  "affected_files": [
    {"path": "app/auth.py", "action": "modify", "symbols": ["login"], "reason": "Add a request limit", "evidence": ["app/auth.py:L2-4"]}
  ],
  "steps": [
    {"id": "S1", "description": "Implement the limit", "files": ["app/auth.py"], "depends_on": [], "constraint_ids": ["C1"], "acceptance_criteria": "Repeated requests receive HTTP 429"}
  ],
  "tests": {"existing_to_run": [], "new_to_add": []},
  "risks": []
}
```

### Deterministic checks and limitations

`validate_plan(plan: ChangePlan, code_context: dict[str, Any], constraints: list[dict[str, str]]) -> PlanValidation` implements the following rules. `PlanValidation` has `valid`, `errors`, and deduplicated `limitations`. `ValidationError` has `category` and `description` plus optional `affected` and `suggested_correction`.

| Validation | Actual rule and boundary |
| --- | --- |
| File declarations | Reject duplicate paths after slash normalization. Reject backslashes, POSIX absolute paths, and parent components. This is a string check. Drive-qualified paths, dot/redundant separators, Windows case equivalence, symlinks, and containment against a real working directory need separate enforcement before editing. |
| Existing and new files | A modify path must exist in the graph file set. A create path must be absent from it. The validator does not check the live filesystem. An existing unindexed file may be classified as new. |
| Symbols and file association | Every supplied symbol must be in the graph's known symbols. If the symbol has an association set, the declared path must be in it. Symbols are optional and based on names, with ambiguous names possible. New symbols need a different representation or can be omitted from `symbols`. |
| Evidence presence and format | Every affected file needs at least one pointer. Accepts `path:Lstart` or `path:Lstart-end`. A create can also have an arbitrary `request:` pointer. Modify evidence must refer to its own canonical graph path. For a create, code evidence may refer to another known file. |
| Evidence lookup and range | Checks graph path and positive ordered ranges against available `file_lines` bounds. With a nonempty retrieval-pointer list, checks exact string membership. Without that list, records a limitation. These are indexed ranges rather than authenticated source bytes or an assessment of evidence relevance. |
| Step IDs and dependencies | IDs must be unique. Dependency IDs must exist. Kahn's topological traversal detects cycles including self-dependencies. It does not say whether the dependency order is semantically correct. |
| Step file references | Each listed step file must be declared in `affected_files`. A step can omit files, and there is no reverse check that every declared file is used by a step. |
| Constraint IDs and coverage | Unknown IDs are rejected and every supplied constraint ID must appear in at least one step. This does not verify the step satisfies the cited requirement. All retrieved evidence retained by the adapter is treated as required. |
| Acceptance criteria | Non-whitespace text per step. No requirement for runnable tests, measurable criteria, a nonempty test plan, or semantic relevance. |

### Demo and implementation lineage

`scripts/demo_planner.py` runs seven terminal sections covering the request and route, Agent 1 pointers, Agent 2 rules with original sources, JSON plan, affected files and steps, acceptance/tests/risks, and validity/attempts. In `--mock` mode it loads `FakeSearch`, `FakeKnowledge`, and `PlanModel` via `runpy` from `tests/test_planner.py`. The default command preflights corpus directory, `MODEL`, provider package, and credential presence, then falls back to labeled simulation if setup is incomplete. If preflight passes and initialization or planning later fails, the real path reports failure. Exit status is 0 for a valid plan and 1 for failure or invalidity on the intended change-request route. The mock prints fixture symbols, paths, rules, and sources, including `app/auth.py:L2-4` and `security_policy.md#Authentication`.

The project history supplied with this handover identifies Daytona's LangGraph plan-and-execute example as the Planner prototype's inspiration. The upstream example uses a structured planning step, explicit execution/check nodes, and bounded retries for execution. Current P3 uses `init_chat_model`, Pydantic, and a Python regeneration loop driven by validation errors. Its repository and policy grounding, schema, and validator are project integration work. The current source has no LangGraph graph, Daytona SDK, sandbox, executor, or verifiable retained upstream source. Cite the pattern and upstream guide when reporting the prototype. The published guide repository carries Apache 2.0. [Daytona example](https://www.daytona.io/docs/en/guides/langgraph/langgraph-plan-and-execute-data-agent/) · [Daytona guides license](https://github.com/daytona/guides/blob/main/LICENSE)

The checked-in Requests source is an Apache 2.0 sample repository. Keep its `repositories/requests/LICENSE` and `repositories/requests/NOTICE` with redistribution. For any copied upstream implementation, preserve the applicable license and notices and document modifications as required by its license. A project-level `LICENSE` was not located. Tree-sitter, NetworkX, CodeT5+, PyTorch, Transformers, NumPy, FastAPI, Pydantic, and LangChain supply established capabilities. The academic contribution is the specific evidence-preserving integration and its evaluation.

## Technology and dependency snapshot

Observed versions are from the project's Windows `.venv`. The checked-in requirements are minimum bounds, and several direct dependencies are missing there.

| Technology | Use | Declared / observed | Requirement |
| --- | --- | --- | --- |
| Python | All stages | 3.11.9 observed; repository has no formal version pin | Use 3.11 for replication |
| PathSpec | Scanner `.gitignore` handling | `>=0.12.1` / `1.1.1` | Repository inventory |
| Tree-sitter / tree-sitter-python | Structural parser | each `>=0.25.0` / `0.26.0`, `0.25.0` | P1 indexing |
| NetworkX | Directed graph and node-link persistence | undeclared / `3.6.1` | Graph construction and root graph tests |
| NumPy | Root vector scoring | undeclared / `2.4.6` | P1 retrieval |
| PyTorch / Transformers / tokenizers | CodeT5+ query and chunk embeddings | undeclared / `2.13.0`, `4.46.3`, `0.20.3` | P1 embedding/retrieval; model available locally or through initial download |
| FastAPI / Uvicorn | HTTP application / server | `>=0.110`, `>=0.29` / `0.141.1`, `0.52.4` | API / HTTP startup |
| Pydantic | API and Planner structures | undeclared directly / `2.13.5` | API and Planner, including mock mode |
| pytest / httpx | Regression suites / FastAPI TestClient | pytest `>=8.0` / `9.1.1`; httpx undeclared / `0.28.1` | Tests |
| pypdf / python-docx / beautifulsoup4 | PDF, DOCX and HTML ingestion | undeclared / absent in root `.venv` | Optional format support and respective nested tests |
| LlamaIndex Core | Nested adapter and persistence experiments | undeclared / absent in root `.venv` | Optional nested adapter/tests |
| LangChain Core, LangChain, and provider integration | Live Planner structured output | undeclared / absent in root `.venv` | Optional for mock; required for configured live generation |

## Evaluation evidence

| Experiment | Result | Source and scope |
| --- | --- | --- |
| Mid-evaluation integrated benchmark | 180 cases. CODE 50, KNOWLEDGE 50, BOTH 80. 100% routing and execution, 180 successes, 0 failures, all categories reported at 100%. | Slides 9–12 and 15. The deck describes fixed vocabulary matching, checking routing/agent selection and execution status. Exact inputs, script and run logs were not located in the checkout or reachable Git history. The deck's 30/17 vocabularies differ from the current nested 10/8 implementation. Historical result as reported. |
| Mid-evaluation automated suite | 83/83 passed | Slide 12. The current root suite has 83 collected cases outside `test_planner.py`, consistent with the count. The slide-era run itself was not reproduced. |
| Current root suite | **95 passed**, one `TestClient`/httpx deprecation warning | Rerun in root `.venv` offline using cached CodeT5+. |
| Current targeted root suite | **31 passed** | `test_planner.py`, `test_router.py`, `test_orchestrator.py`. Included within 95. |
| Current Planner-specific suite | **12 passed** | `test_planner.py`. Included within 31. Covers schema/grounding checks, route priority, both-agent propagation, simulated model failures/repair, and real P2 code with a temporary Markdown corpus. |
| Current nested route suite | **9 passed** | `test_phase19.py` and `test_phase20.py` from the nested workspace. Separate collection from the root suite. |
| Simulated Planner demo | Exit 0, `change_request`, `VALID` after 1 generation attempt | Both explicit `--mock` and the default command with missing configuration. Fixture retrieval, policy, and model. The unit tests exercise bounded repair. |
| Current root repository Q&A benchmark | **80 cases**. Symbol hit 1.000, file hit 1.000, intent accuracy 1.000, citation validity 1.000, citation presence 1.000, missing citations 0.000. | Reran `python -m evaluation.run_benchmark` offline. `evaluation/dataset.py` contains 20 location, 20 dependency, 40 explanation cases. Uses actual local P1 retrieval and the default mock answerer. Root `QueryRouter` alone also matched all 80 labels. |
| Nested retrieval evaluation utilities | Four example cases in `agent-2-workspace/our-agent-2/app/knowledge/evaluation/dataset.py` | `RetrievalEvaluator` and metric helpers cover document IDs, hit rate, precision/recall and reciprocal rank. No measured enterprise corpus result located. |
| Live P3 and historical-change Planner benchmark | Pending | No configured corpus or live model path exercised in this inspection. No dedicated historical-change Planner dataset, run script, or results found. |

`EvaluationRunner` calls Q&A for each of the 80 cases and checks whether any expected symbol and any expected file appear in the assembled context. It compares intent equality and reads citation flags. This is a hit-rate measure, with no absent-file penalty or semantic correctness review. Hardcoded keyword patterns, target-specific aliases, and author-designed prompts make both intent matching and repository retrieval susceptible to dataset overlap. The slide benchmark's rule-aligned queries likely contribute to its reported 100%, but the degree cannot be quantified without the prompts. A mock answerer emits IDs directly from the prompt, so citation presence/validity here shows mechanical evidence plumbing. Defensible claims are confined to these datasets and fixtures. Counts overlap and should be reported individually.

## Current stage status

| Stage | Implementation / integration | Evidence | Remaining work |
| --- | --- | --- | --- |
| P1 Repository RAG | Implemented in `app/{repository,parser,graph,embedding,retrieval}` with Q&A and P3 integration | Local CodeT5+ retrieval and the root benchmark rerun; mock Q&A generator | Improve index provenance, portability, cross-project retrieval evaluation |
| P2 Enterprise Knowledge | Implemented in nested workspace; root integration via `knowledge_adapter.py` | Real ingest/retrieval code with fixture documents and nested route tests | Configure an approved real corpus, assess relevance and policy scope |
| P3 Planner | Implemented in `planner.py` and `orchestrator.py`; Python and terminal interface available | Fixture generation and deterministic tests verified | Live provider run and true target/corpus demonstration; benchmark, robust error/result contract and API exposure if required |
| P4 Coding Agent | Planned; `coding` is a routing label | Pending | Scoped patch generation and reviewable diff |
| P5 Testing Agent | Planned; `TestPlan` and repository test lookup are preparatory | Pending | Execute existing/generated tests in an isolated environment and capture results |
| P6 Human Approval | Planned | Pending | Approval/rejection with auditable, revision-bound state |
| Web UI | Planned | Pending | Surface evidence, plan, patch, tests, and approvals |
| End-to-end integration | Partial through P3 orchestrator; no complete change lifecycle | Simulated demo, automatic fallback, and underlying P1/P2 checks verified | Real P3 demonstration and integration through P4–P6 |
| Final evaluation | Planned; `evaluation/` and nested metrics cover narrower questions | Preliminary routing/retrieval and tests only | Evaluate planning quality, code correctness, testing, and overall completion |

## Windows PowerShell reproduction

Run from the project root except where indicated. The fresh setup commands below are derived from source and the observed environment. Existing-venv tests and the benchmark/demo commands that follow were run. Git and Python 3.11 should be available on `PATH`. The sample repository and index JSON are already checked in.

```powershell
py -3.11 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip install 'pydantic>=2' 'networkx==3.6.1' 'numpy==2.4.6' 'torch==2.13.0' 'transformers==4.46.3' 'httpx==0.28.1'

# Optional formats and full nested workspace tests
& $py -m pip install pypdf python-docx beautifulsoup4 llama-index-core
```

Indexing and API startup commands below are source-derived. Indexing replaces the checked-in artifacts at the given paths. Run it intentionally for a new snapshot, keeping all artifacts paired with the exact source revision. Setup with no CodeT5+ cache can download model weights and model code.

```powershell
& $py -m app.main repositories/requests --output data/repository.json
& $py -m app.parser.main repositories/requests --output data/chunks.json
& $py -m app.graph.main data/chunks.json
& $py -m app.embedding.main data/chunks.json
& $py -m app.retrieval.main 'Where is Session defined?'
& $py -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

In a second PowerShell session, an Agent 1 Q&A example is:

```powershell
$body = @{ query = 'Where is Session defined?'; top_k = 5; max_context_chunks = 12 } | ConvertTo-Json
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/questions' -Method Post -ContentType 'application/json' -Body $body
```

Verified commands using the existing `.venv`, with Hugging Face configured for cached-only operation:

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
& $py -m pytest -q -p no:cacheprovider
& $py -m pytest -q -p no:cacheprovider tests/test_planner.py tests/test_router.py tests/test_orchestrator.py
& $py -m pytest -q -p no:cacheprovider tests/test_planner.py
Push-Location agent-2-workspace/our-agent-2
..\..\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_phase19.py tests/test_phase20.py
Pop-Location
& $py scripts/demo_planner.py --mock
& $py scripts/demo_planner.py  # verified automatic fallback with missing configuration
& $py -m evaluation.run_benchmark
```

For a live run, first choose a specific change on the currently indexed target and place relevant, approved documents in a dedicated directory. A UTF-8 Markdown file with headings is simplest. Use an approved provider for the source excerpts and document content, or a local provider. The shell supplies credentials via its environment. There is no project `.env` example or automatic dotenv loading. These commands are source-derived, without a live credential, corpus, or paid execution during inspection.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install langchain langchain-core langchain-openai
$env:KNOWLEDGE_CORPUS_DIR = 'C:\path\to\approved-project-documents'
$env:MODEL = 'openai:gpt-4.1-mini'  # example from the project; choose a supported model available to your account
# Set OPENAI_API_KEY in this PowerShell session via your secret manager before the run.
& $py -c "from app.agents.knowledge_adapter import create_knowledge_agent; r=create_knowledge_agent().ask('What requirements govern request redirects?'); print([(e.title,e.section) for e in r.evidence])"
& $py scripts/demo_planner.py --request 'CHANGE_REQUEST: Plan a change to Session.resolve_redirects consistent with the approved redirect policy.'
```

The demo recognizes `openai`, `anthropic`, `google_genai`, `groq`, and `ollama` and looks for the matching `langchain-*` package. Its key checks are `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, and `GROQ_API_KEY`, respectively, with no key check for Ollama. Provider configuration and a reachable model remain prerequisites. If CodeT5+ needs first-time setup, permit the download explicitly in the new environment and remove the two offline flags from that terminal session. A valid live result should lack the simulated banner and contain actual target-repository and approved document evidence.

## Technical debt and execution risks

| Priority | Issue | Development consequence |
| --- | --- | --- |
| Next live demo | Missing model setup and real corpus, plus missing direct dependencies in `requirements.txt` | Record tested versions and model revision. Confirm the corpus has relevant rules for a request on the actual indexed tree. A demo success alone can be fixture fallback, so check the banner and sources. |
| Next live demo | Hardwired repository/graph paths and index drift | Match the source tree and all artifacts, and use a request that actually applies to Requests unless another repository has been indexed and wired. The built-in mock task targets an authentication endpoint and its fake path is not a valid live Requests target. |
| Before P4 writes | Indexed path checks are not a filesystem boundary | Resolve against the target root and enforce an allowlist, symlink/containment checks, and review of the resulting diff in an isolated worktree. Treat model output and retrieved text as untrusted input. |
| Before using private corpora | Prompt exposure and data scope | The current Planner sends source excerpts and document content, potentially with local source paths, to the configured model. The core P2 path does not apply separate authorization, redaction, or conflict filters. Use approved inputs and provider, and avoid logging private raw evidence unnecessarily. |
| Before HTTP or UI integration | Plan result missing from the public schema; early failure envelopes differ; malformed mappings can escape | Define a typed Planner response that preserves failure data, testing malformed provider outputs and missing evidence separately. Keep Q&A's existing contract available. |
| Before quality claims | Hardcoded routing can misclassify ambiguous or novel requests; retrieval uses lexical heuristics and hash embeddings, uneven context budgets, no relevance floor for P2, and no independent plan scoring | Preserve a fixture regression set, evaluate paraphrases and independent prompts, and compare retrieval/validation variants with controlled inputs. A `valid` plan can still be incomplete, wrong, unsafe, or based on irrelevant evidence. |
| Later | Overlapping tooling and standalone APIs | Consolidate entry points only with explicit compatibility goals. Nested Agent 2 extensions, Q&A graph expansion, and Planner retrieval currently have different responsibilities and paths. |

## Remaining development and academic evaluation

1. **Finish the genuine P3 demonstration.** Pick an indexed repository revision and an approved document set with clear requirements. Verify P1 results and call `KnowledgeAgent.ask()` to inspect P2 attribution before using a live structured-output model. Capture sanitized evidence, model ID, configuration and final result. Document a failure case for missing policy evidence alongside the successful run. This establishes operational grounding and traceability.
2. **P4 Coding Agent.** Consume a valid `ChangePlan` pinned to the input repository revision with its grounding envelope and step dependencies. Generate a unified diff in an isolated worktree from the allowlisted files and checked create paths. Reuse Git diff/apply tooling and an existing patch generator where suitable. Check actual changed paths before handoff. Preserve plan IDs and policy/evidence links so the developer can inspect why a change was proposed. Present scope expansion for review.
3. **P5 Testing Agent.** Derive candidate tests from `TestPlan`, dependency/test retrieval, acceptance criteria, and relevant constraints. Reuse the project's test runner and bounded subprocess execution in an isolated environment. Record exact commands, environment, baseline vs patched results, timeouts, failures, and test additions. Distinguish existing regressions from new acceptance coverage.
4. **P6 Human Approval and Web UI.** Present request, sources, plan validity, patch, test output, and open questions in a review workflow. Keep accept/reject/revise decisions recorded against a specific diff and revision. Integrate the UI only after the terminal workflow works, and preserve final human control over applying changes.
5. **Final evaluation.** Measure retrieval, planning, code correctness, test success and task completion separately. Original comparisons in slide 14 include knowledge-grounded vs simple coding LLM, single-agent vs multi-agent, semantic-only vs hybrid retrieval, structural vs semantic retrieval, and validation vs no validation. These are prospective experiments.

### Feasible Planner benchmark

- Label **20–50 historical changes** with repository identity, parent commit, request text available before the change, relevant pre-change policy versions, and expected files/symbols or acceptable alternative solutions. Select representative issue types and sizes. Use issue text or independently paraphrased goals with answer-revealing implementation details scrubbed. Use post-change diffs only to label outcomes and hold out cases used in tuning. Index only the parent snapshot and retrieve from the policy version available then. Keep expected diffs and labels outside the index and prompt. Track test-only files and commits with incidental formatting or generated artifacts separately.
- Score file-level precision, recall and F1 using the proposed vs labeled file sets. Score symbol recall on file-qualified ground truth, and report unindexed gold files for context. Report structural validity, hallucinated-file rate under pre-change inventory and valid create semantics, and repair success among initially invalid plans. Record zero-denominator conventions and first-pass vs final metrics. Score constraint coverage twice, as ID coverage and reviewer-assessed fulfillment. Assess relevance, feasible ordering, acceptance criteria, and needed scope by reviewers using a defined rubric.
- Compare full grounded Planner with versions lacking enterprise evidence, graph expansion, or validator feedback, plus a plain LLM baseline. For the no-P2 condition use an experimental runner that explicitly omits its inputs. The production orchestrator intentionally stops when it has no cited enterprise evidence. For no-validation, capture the raw plan and score it externally with the same criteria. Keep model, snapshot, task, output schema, and comparable context budgets fixed. Report attempts, latency, spend, failure modes, sample variance, and any differences in input budget.
- Once P4–P6 exist, independently assess patches with regression/acceptance tests and developer review, then track end-to-end completion and approval. A historical implementation is a reference solution and may not be the only acceptable one. The current `evaluation/` and nested metric helpers are reusable building blocks only. No dedicated historical-change Planner benchmark has been located or executed here.

## Git and working-tree state

`main` → `4a80a594f090d10be9d612fa2945318db2044e31` (`Ignore local reference repositories`). Relevant history includes `77639fa` Agent 2 phases 10–23, `9e8b16f` Agent 2 through phase 9, `f1404e5` LlamaIndex test fixes, `8e71029` LlamaIndex integration, `ae1729a` API/retrieval context/evaluation, and `24eeae0` the earlier root retrieval/graph/tests commit. The last title uses “coding agent” for earlier repository-side work. The current `coding` intent still lacks a P4 executor.

**Modified before writing the handover:** `README.md`, `agent-2-workspace/our-agent-2/app/knowledge/loaders/__init__.py`, `app/agents/orchestrator.py`, `app/api.py`, `app/query/router.py`. **Untracked implementation:** `app/agents/knowledge_adapter.py`, `app/agents/planner.py`, `scripts/demo_planner.py`, `tests/test_planner.py`. The two new root Markdown files are the documentation outputs. To transfer the exact implementation, carry over the dirty checkout or the tracked diffs and each of the four untracked implementation files. `git diff` alone cannot capture untracked files.

```powershell
git rev-parse HEAD
git status --short --untracked-files=all
git diff -- README.md app/agents/orchestrator.py app/api.py app/query/router.py agent-2-workspace/our-agent-2/app/knowledge/loaders/__init__.py
git ls-files --others --exclude-standard
```

## Immediate Next Task

Run and record the first genuine end-to-end P3 demonstration on a specific indexed Python change with approved enterprise documents and a real structured-output model. Use `app/agents/knowledge_adapter.py`, `app/agents/planner.py`, `app/agents/orchestrator.py`, `app/api.py`, and `scripts/demo_planner.py` as the entry points. Start with a small Markdown corpus and a concrete request about an indexed symbol to minimize ingestion and retrieval ambiguity. Use a cached CodeT5+ model, LangChain plus the chosen provider package, and the proper credentials or local service.

Run the knowledge preflight and live-demo commands above. The acceptance record should include actual repository-relative evidence, a real corpus source and expected rule, a non-simulated structured plan, constraint IDs linked to steps, and the final validation status and attempt count. Record the repository/index revision, corpus version, and provider/model without secrets. Confirm the request follows `change_request` and verify that missing corpus evidence produces an explicit invalid outcome. Rerun the targeted 31-test command as a regression check if code changes are needed. Assess the resulting plan manually for policy relevance and practical steps before starting P4.
