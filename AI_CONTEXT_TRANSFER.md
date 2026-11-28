# My B.Tech project context for a new assistant

**Repository revision** `main` at `4a80a594f090d10be9d612fa2945318db2044e31` (`Ignore local reference repositories`). **Uncommitted changes exist**, including the Planner implementation. This context describes the working tree inspected on **28 November 2026**. A checkout of the commit alone omits P3. I have included the relevant dirty files below and the detailed reference in `PROJECT_HANDOVER.md`.

## PROJECT CONTEXT

I am developing **Adaptive Enterprise Multi-Agent Coding System: A Knowledge-Grounded Multi-Agent Workflow for Enterprise Software Development** for my B.Tech Computer Science and Engineering final-year project. My repository is `enterprise-multi-agent-coding-system`. My original 15-slide `Adaptive_Enterprise_Multi-Agent_Coding_System_Updated.pptx.pdf` is the academic baseline from before P3. Please use the source and evidence in this handover for current implementation status.

My research motivation is that a generic LLM prompt may lack the repository structure, cross-file relationships, existing implementations, internal APIs, architecture, coding standards, and validation requirements that matter in enterprise development. Changes that conflict with those constraints create rework and review overhead. Repository-aware systems can retrieve implementation context. Enterprise documentation systems retrieve organizational policy and architecture. My project joins these signals in a workflow with specialized agents, validation, and developer oversight.

The presentation positions the work alongside Repository-Aware Code Systems (AutoCodeRover, A³-CodGen, CATCODER, Code Graph Model), LLM Software-Engineering Agents (SWE-agent, CodeAgent, Agentless, OpenHands), and Enterprise Knowledge RAG (RAG4Tickets, RAGVA). That is my academic framing. Present the project contribution as evidence-preserving workflow integration and its evaluation. RAG, graph retrieval, structured generation, and specialized agent roles have established precedents.

## PROJECT OBJECTIVE

My research question is how to build a knowledge-grounded multi-agent coding system that uses enterprise documentation and repository knowledge to plan, generate, and test software changes while keeping a human developer in control of the final changes. The inputs are a developer request, a repository, and enterprise documentation. The target process is knowledge retrieval, planning, coding, and testing. The target outputs are proposed software changes and test results for human approval. My design principle is **AI proposes → AI validates → Human decides**.

The original assumptions include source-parseable Python, retrievable structured or unstructured documentation, a limited LLM context window, cross-file dependencies, human review before commits, and correctness assessment using existing and generated tests. I want my final report to measure each step with the evidence appropriate to it.

## Progress Since Mid-Project Evaluation

- **Slides 2–5** established the motivation and gap, problem statement, assumptions, and related work. **Slides 6–10** described Agent 1 Repository Intelligence and Agent 2 Enterprise Knowledge as the implemented knowledge layer of a proposed integrated pipeline. Slide 9's deterministic `CODE`/`KNOWLEDGE`/`BOTH` routing used vocabularies described as 30 code and 17 knowledge terms. The nested three-route implementation in my current checkout uses 10 and 8 terms. The active root router has a different intent scheme and the new Planner branch.
- **Slides 11–12** reported 180 integrated routing and execution cases (50 CODE, 50 KNOWLEDGE, 80 BOTH), with 100% routing accuracy, 100% execution success, and 83/83 automated tests. The archived inputs and run log were not located. The 180 cases evaluated routing, agent selection and execution at the knowledge layer. Separate experiments are needed for retrieval quality, plan quality, and generated-code correctness.
- **After the presentation**, I implemented P3 with `ChangePlan`, `change_request` routing, both-agent context inputs, original source preservation, deterministic checks, a bounded repair loop, a terminal demo, and tests. P3 turns the two knowledge sources into an inspectable proposal with file evidence, step dependencies, constraint IDs, and acceptance criteria. The live model and approved enterprise corpus still need an end-to-end run. I have no executed Planner historical-change benchmark.
- **Slide 13** highlighted context relevance and size, combining repository and document context, dependency reproducibility, and limits of routing-only evidence. P3 defines the first explicit downstream handoff, while these concerns still matter. **Slides 14–15** set the sequence P1 Repository RAG → P2 Documentation Agent → P3 Planner → P4 Coding → P5 Testing → P6 Human Approval + Web UI + Final Evaluation. P4 should consume the plan, P5 should independently exercise the diff, and P6 should let the developer inspect and decide.

## CURRENT ARCHITECTURE

My root runtime has two paths. Repository Q&A routes by intent, retrieves Agent 1 context, assembles related code, and generates an evidence-tagged answer. It uses a mock answer client by default. A change request routes through `AgentOrchestrator.run`, which retrieves Agent 1 excerpts first, then calls Agent 2's `KnowledgeAgent.ask()`, then gives both sets of evidence to the Planner. The Planner returns its structured output, validation status, attempts, and provenance. It regenerates plans only when a structured result fails deterministic validation. The terminal demo reads the raw orchestrator result.

The root FastAPI endpoint `POST /api/v1/questions` remains a Q&A surface. It accepts `{query, top_k=5, max_context_chunks=12}` and exposes answer, sources, context, evidence, citations, and citation flags. It can invoke the Planner on `change_request`, after which it falls back to repository search and returns the Q&A schema. The structured plan and failure result are available through the orchestrator and demo. The nested Agent 2 workspace also has its own `MultiAgentService` and standalone `/knowledge/query` and `/health` API. The root service uses the nested knowledge agent directly.

## WHAT IS ALREADY IMPLEMENTED

### P1 Repository RAG / Repository Intelligence

The file scanner recognizes several languages using extensions, PathSpec, and ignore rules. `RepositoryIndexer` parses Python only using Tree-sitter. `PythonParser` produces symbol-level classes, functions, and methods with source, file/line locations, parent/child, imports, calls, inheritance, type hints, and test hints. `CodeGraphBuilder` uses NetworkX and writes node-link JSON with `DEFINED_IN`, `IMPORTS`, `INHERITS_FROM`, `CALLS`, and `TESTS` support. The checked-in graph has no `TESTS` edges. `USES_TYPE` is derived by the Q&A context code. Relationships are syntax-level approximations.

The default target is vendored `repositories/requests`. `data/repository.json` inventories 37 Python files. `data/chunks.json` contains 485 chunks across 29 paths, `data/graph.json` indexes those chunks plus unresolved targets, and `data/embeddings.json` has 479 vectors, omitting six chunk IDs. HF `Salesforce/codet5p-110m-embedding` creates normalized 256-dimensional vectors with 512-token truncation. `HybridRetriever` uses NumPy cosine search, lexical symbol matches and aliases, candidate merge, one-hop graph neighbors, and heuristic reranking. `CodeRetriever` wraps results with source and type information. Root Q&A additionally assembles graph, type, and related-test context and assigns `[E<n>]` evidence IDs. P3 consumes search hits and graph metadata through its own adapter.

### P2 Enterprise Knowledge / Documentation Agent

The implementation lives in `agent-2-workspace/our-agent-2/app/knowledge/`. The root adapter appends the nested `app` directory to root `app.__path__`, constructs `KnowledgeAgent(HashEmbeddingProvider())`, and recursively ingests the directory passed explicitly or by `KNOWLEDGE_CORPUS_DIR`. Formats are Markdown (`.md`, `.markdown`), `.txt`, `.rst`, `.pdf`, `.docx`, `.html` and `.htm`. The three binary/HTML parsers require their optional packages. `MarkdownSectionParser` uses headings when present. `DocumentChunker` defaults to 1,200 characters with 150 overlap and retains section and source metadata.

The active P2 path uses an in-memory vector index with deterministic 128-dimensional hash embeddings plus keyword matching. It combines rankings by adding reciprocal ranks and defaults to five results. `KnowledgeAgent.ask(question, top_k=5)` returns a `KnowledgeAgentResponse` with `answer`, `evidence`, and `citations`. Evidence has `chunk_id`, `document_id`, `source`, `title`, `section`, `content`, and `score`. P3 retains the exact `content` and `source` fields, mapping them to `{id: "C1", rule: <content>, source: <source>}`. IDs are per run. This treats whole evidence excerpts as constraints. P2's nested enterprise filters, conflict logic, advanced retrieval pipeline, and LlamaIndex adapters are available for further integration. The current root Planner wiring uses the basic hybrid agent, with an extractive default answer and no persistent enterprise index. No approved real corpus is bundled. Tests exercise an actual temporary Markdown corpus and source preservation.

### P3 Planner

`get_code_context(request, toolkit)` uses `toolkit.repository_search.run(request, top_k=12)`, then adds `summary`, graph-based `files`, `symbols`, `symbol_files`, `file_lines`, and exact `evidence` pointers such as `src/requests/sessions.py:L100-130`. Graph metadata is read from `data/graph.json` when it is absent on the retriever. Missing tools or empty hits raise. `get_knowledge_context(request, agent)` calls `.ask()` and requires at least one result with source and content. Context failure stops generation before the model is called. An unset `KNOWLEDGE_CORPUS_DIR` produces an empty knowledge agent.

`ChangePlan` requires `task_summary`, `affected_files`, one to ten `steps`, and `tests`. `assumptions`, `open_questions`, and `risks` default to empty string lists. Each affected file requires `path`, action `modify` or `create`, and `reason`, with lists `symbols` and `evidence`. Each step requires `id`, `description`, and `acceptance_criteria`, with lists `files`, `depends_on`, and `constraint_ids`. `TestPlan` has optional list contents `existing_to_run` and `new_to_add`.

`validate_plan` checks canonical-looking paths, duplicate declarations, modify/create against the graph file set, symbol membership/file association, required evidence, exact retrieved pointers when present, and line ranges within the indexed bounds. A create can cite a `request:` pointer or known repository context. It checks step ID uniqueness, existing dependency IDs, acyclicity, declared file references, nonblank acceptance criteria, coverage of all supplied constraint IDs, and rejection of unknown IDs. This is structural validity. Scope enforcement against the real filesystem, semantic policy compliance, and code correctness remain separate work.

`run_planner(request, *, code_context=None, constraints=None, model=None, max_repairs=2)` uses an injected structured-output model or LangChain `init_chat_model` via `MODEL=provider:model`. Pass both contexts when calling directly. It sends repository excerpts, known files/symbols, cited constraints, and previous validation errors to `model.with_structured_output(ChangePlan).invoke(prompt)`. Repair allows at most three total generation attempts. It returns `{plan, valid, validation_errors, limitations, attempts, error, grounding}`. Exhaustion returns the final invalid plan and errors. Upstream context failures have a smaller envelope. A malformed mapping can cause the Planner exception handler to raise during serialization, and the root orchestrator catches that error.

## IMPORTANT FILES AND INTERFACES

| Path | What I use it for |
| --- | --- |
| `app/query/router.py` | `QueryRouter.route` applies blank, change_request, location, dependency, debugging, coding, explanation, and general priority. Use `CHANGE_REQUEST:` for reliable Planner routing. Ordinary `coding` is an intent without a P4 handler. |
| `app/agents/orchestrator.py` | `AgentOrchestrator(router, toolkit=None, repository_search=None, knowledge_agent=None, planner_model=None).run(query, context=None)` returns `{agent, intent, query, context, result}`. |
| `app/agents/planner.py` | Schema, P1/P2 context adaptation, `validate_plan`, generation and bounded repair. |
| `app/agents/knowledge_adapter.py` | `create_knowledge_agent(corpus_dir=None)` loads P2 and configured documents. |
| `app/api.py` | `create_repository_qa_service(llm_client=None, knowledge_agent=None, planner_model=None)` wires toolkit, KnowledgeAgent, orchestrator, and Q&A. Inspect `service.orchestrator.run(...)` for raw planning output. |
| `app/retrieval/searcher.py`, `search.py`, `context_builder.py` | Active `CodeRetriever.search(query, top_k=5)`, internal `HybridRetriever`, and additional Q&A context assembly. |
| `agent-2-workspace/our-agent-2/app/orchestrator/` | Separate older `CODE`, `KNOWLEDGE`, `BOTH` service using substring rules and dictionary-shaped `.query()` responses. The active root change-request path uses `.ask()` instead. |
| `scripts/demo_planner.py`, `tests/test_planner.py`, `evaluation/` | Demo, P3 fixtures and tests, and the distinct 80-case repository Q&A benchmark. |

My dirty tracked files were `README.md`, `app/agents/orchestrator.py`, `app/api.py`, `app/query/router.py`, and `agent-2-workspace/our-agent-2/app/knowledge/loaders/__init__.py`. My untracked implementation files were `app/agents/knowledge_adapter.py`, `app/agents/planner.py`, `scripts/demo_planner.py`, and `tests/test_planner.py`. Transfer them along with the tracked diffs if moving beyond this workspace. `git diff` does not include untracked files. `PROJECT_HANDOVER.md` and this file are the new documentation outputs.

## DESIGN DECISIONS

I use deterministic routing, explicit evidence gathering, Pydantic structured output, bounded repair, and a separate validator so I can inspect the plans and errors. A change request can be triggered by the explicit prefix, planning phrases, or selected edit verbs combined with policy/compliance language. I keep policy sources attached to the grounding envelope for the reviewer. The default CLI falls back to labeled fixture output when its configuration preflight fails. The real path can still fail during initialization, retrieval, or generation and reports those failures.

My prototype history references the Daytona LangGraph plan-and-execute pattern. The active Planner uses ordinary Python and LangChain structured output. Its bounded loop repairs invalid plans before there is an executor. The Daytona example uses graph nodes and a sandbox to run steps. Cite Daytona as prototype inspiration and the repo handoff as the integration contribution. Preserve upstream notices for copied code and the vendored Requests Apache 2.0 license and NOTICE. [Daytona guide](https://www.daytona.io/docs/en/guides/langgraph/langgraph-plan-and-execute-data-agent/) · [Daytona guides license](https://github.com/daytona/guides/blob/main/LICENSE)

## TECHNOLOGY STACK

My tested `.venv` uses Python 3.11.9, Tree-sitter 0.26.0 with Python grammar 0.25.0, NetworkX 3.6.1, NumPy 2.4.6, PyTorch 2.13.0, Transformers 4.46.3, FastAPI 0.141.1, Uvicorn 0.52.4, Pydantic 2.13.5, pytest 9.1.1 and HTTPX 0.28.1. `requirements.txt` covers only some of these. Add NumPy, NetworkX, Torch, Transformers, Pydantic 2 and HTTPX for a fresh environment with this workflow. `pypdf`, `python-docx`, and `beautifulsoup4` serve optional formats. `llama-index-core` serves nested adapter and persistence tests. LangChain plus the matching provider integration is for live P3.

## VERIFIED TEST RESULTS

- Root default suite **95 passed** with one Starlette `TestClient`/httpx deprecation warning. The explicit suite `tests/test_planner.py tests/test_router.py tests/test_orchestrator.py` gave **31 passed**. `tests/test_planner.py` alone gave **12 passed**. The 12 are part of 31, and 31 are part of 95.
- Nested `tests/test_phase19.py tests/test_phase20.py` gave **9 passed** in the Agent 2 workspace. The tests use stub agents where applicable. They exercise the surviving older route interface without reproducing all 180 historical cases.
- `scripts/demo_planner.py --mock` and the default configuration fallback both finished `VALID` after one generation attempt using fixture search evidence, a fixture enterprise rule and a mock model. Tests exercise invalid and exhausted repair cases.
- `python -m evaluation.run_benchmark` reran the separate **80-case** Requests Q&A benchmark. It had 20 location, 20 dependency and 40 explanation queries. Symbol hit, file hit, intent accuracy, citation presence and citation validity were all 1.000, with missing citations 0.000. Retrieval ran with cached CodeT5+. Answers were mocked, and hit rates check presence of any expected item. This setup measures dataset-specific retrieval and mechanical citation handling. Hardcoded vocabulary and target-specific aliases limit generalization. The deck's original 83/83 and 180-case results remain historical.

## CURRENT CONFIGURATION

Use the repository root in PowerShell. The complete fresh install, index building, API startup and live configuration commands are in `PROJECT_HANDOVER.md`. Run the root tests with CodeT5+ cached if working offline.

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
& $py -m evaluation.run_benchmark
```

For live P3, set `KNOWLEDGE_CORPUS_DIR` to an approved document directory and `MODEL` to a supported `provider:model`. For OpenAI, install `langchain langchain-core langchain-openai` and set `OPENAI_API_KEY` through a secret store. Use a real request for the indexed repository. The default auth example is for the mock. `& $py scripts/demo_planner.py --request 'CHANGE_REQUEST: Plan a change to Session.resolve_redirects consistent with the approved redirect policy.'` is a source-derived example if the corpus contains a relevant rule. Verify that the terminal output has real sources and no simulated banner.

## KNOWN LIMITATIONS

P1 and P2 relevance still need evaluation on larger and more diverse inputs. P2 hash vectors and unconstrained top-k can promote irrelevant excerpts. P3's graph membership omits unindexed files, its line ranges come from chunks, and Windows path normalization is insufficient for an editor or execution boundary. Its checks cannot establish the relevance of evidence or whether a step satisfies a policy. The read-only prompt can expose source and document text to the configured provider. Use an approved corpus and provider and preserve sanitized outputs. The root HTTP contract does not expose P3 plans, and the core `.venv` lacks live-provider and optional format packages. There is no real P3 run recorded here.

## REMAINING PIPELINE

I want to finish the live P3 demonstration first. P4 should consume a validated plan and its evidence at a known repository revision, produce a reviewable patch in an isolated worktree, and check the actual changed paths against the approved scope. Use existing Git patch tools where practical. P5 should use existing tests plus acceptance-driven tests, execute them with time limits, and record command output, baseline failures, and results. P6 should present sources, plan, diff and tests for an explicit human accept/reject decision through a small Web UI, then support the final evaluation.

## EVALUATION PLAN

I plan to create 20–50 historical-change cases with request text derived from pre-change information, an indexed parent commit, the policy available at the time, and labeled expected files/symbols. Keep the solution diff and labels out of retrieval and prompts, allow acceptable alternative solutions, and hold out tuning cases. Measure file precision/recall/F1, symbol recall, hallucinated-file rate, first-pass and final validity, and repair success. Score constraint ID coverage and human-assessed policy fulfillment separately. Use review rubrics for evidence relevance, feasible sequencing, acceptance criteria, and completeness. Compare full P3 with no enterprise context, no graph expansion, no validation feedback, and a plain LLM baseline. Control model and task inputs and record costs, attempts, and latency. Evaluate generated patches and end-to-end completion after P4–P6 exist. No historical-change Planner evaluation has been executed.

## IMMEDIATE NEXT TASK

Help me run a genuine P3 demonstration before developing P4. Verify the target and its index, prepare a small approved corpus, inspect `create_knowledge_agent().ask(...)` evidence, and use the configured structured-output model via `scripts/demo_planner.py`. Success is a non-simulated result with real repository evidence, a source from the approved corpus, a structured plan with constraint IDs linked to steps, and recorded final validity and attempts. Capture the revision, corpus version and model without secrets. Also verify explicit failure when cited policy evidence is missing. If work on integration is needed, rerun the 31 targeted tests and record the actual output.

## DEVELOPMENT PREFERENCES

I have limited project time and prefer small, evidence-driven changes and reuse of suitable open-source components. Keep P1–P3 operational while extending the pipeline. Inspect the actual source and dirty-tree state before changing files. Preserve existing working implementations, reuse code where practical, and never fabricate evaluation results.
