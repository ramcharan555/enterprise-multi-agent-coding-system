# Adaptive Enterprise Multi-Agent Coding System

The project studies how to use repository and enterprise knowledge together to produce reviewable software changes. It preserves the original research questions about repository context, cross-file dependencies, and enterprise constraints. The implemented workflow understands a developer request, plans when necessary, implements an isolated patch, validates it, and escalates when the evidence is insufficient.

## Components and contracts

| Stage | Implementation | Contract and provenance |
| --- | --- | --- |
| P1 Repository Intelligence | Python AST chunks, dependency graph, CodeT5+ retrieval, file/symbol tools and context assembly | Request, symbols, indexed file paths, exact line ranges and source excerpts. P6 checks chunk/vector IDs, graph coverage and current indexed ranges. |
| P2 Enterprise Knowledge | Nested Knowledge Agent with document loading, section chunking and hash-embedding retrieval | Original source, retrieved rule text and constraint IDs. Adaptive decisions require sourced applicability or an explicit sourced exemption. P6 uses the mapped project-authored Markdown sources. |
| P3 Planner and semantic review | Gemma 4 structured `ChangePlan`, reference and dependency checks, bounded revisions and review | Affected files, referenced symbols, evidence, ordered dependencies, constraint IDs and tests. Structural validation and semantic review produce separate evidence. |
| P3.5 Adaptive Orchestration | `TaskAssessment`, deterministic `AdaptiveDecision`, and `AdaptiveWorkflow` | Fast specification for an eligible localized task, a reviewed plan when required, or an escalation with blockers, scope and evidence. Unknown risk, missing requirements and relevant policy conflicts block handoff. |
| P4 Coding Agent | Exact-text edit proposals, snapshot-scoped validation, Python syntax checks and Git patch replay in a temporary workspace | Exact patch bytes and hash, original and patched file hashes, scope manifest and handoff fingerprint. Model requests for scope expansion return to assessment. |
| P5 Testing Agent | Independent replay, trusted pytest baseline and patched runs, per-check policy evidence and bounded repair | Expected fail-to-pass and pass-to-pass outcomes, collection and skip differences, baseline failures, introduced regressions and the final patch. A repair reuses P4 within the original scope. |
| P6 Developer Workspace | FastAPI workflow endpoints, SQLite run/event store, React and TypeScript workspace | Live versus archive execution, recorded progress, decision and evidence tabs, unified diff, verification dashboard, conditional intervention and terminal artifact exports. |

## Workflow and authorization

```mermaid
flowchart LR
    A[Developer request] --> B[Repository and policy retrieval]
    B --> C[Adaptive assessment]
    C -->|Scoped low risk| D[Fast specification]
    C -->|Planning required| E[Plan and review as required]
    C -->|Blocked| I[Human intervention]
    D --> F[Isolated coding and patch verification]
    E --> F
    E -->|Unresolved findings| I
    F --> G[Baseline and patched tests]
    G -->|Trusted regression| H[Bounded P4 repair]
    H --> G
    G -->|All required checks pass| J[Verified proposed patch and report]
    F -->|Scope or provider issue| I
    G -->|Verification incomplete| I
    I -->|Validated clarification or retry| B
```

Two exact, server-owned Requests profiles supply a reviewed assessment. Custom requests can retrieve repository and enterprise evidence and report missing scope or policy. For eligible custom escalations, the local operator can record clarification that narrows the request to an exact supported profile. One same-scope retry is available after a coding-provider failure. The backend validates the revision, snapshot and permissible action before returning to retrieval. Recorded decisions and blocked attempts remain in the run report.

The trusted-host runner starts children only for pinned Requests manifests and approved source variants, with approved selectors and an allowlisted environment. See the [P5 report](P5_TESTING_AGENT_REPORT.md#execution-environment-and-safety) for actual isolation guarantees. The workflow service exposes no endpoint for high-risk authorization, filesystem uploads or applying a patch to the repository.

## Provenance

P6 records a workspace digest over indexed artifacts, approved policy documents and indexed source files. P4 separately binds the narrower original and patched scope to the handoff. P5 links independent baseline and patched results to the final patch. P6 persists original revision and event timestamps, provider telemetry when available and a digest over the stored result. It rechecks the current workspace and patch evidence when serving a verified diff. Archive hashes and their execution modes remain distinct from current workflow events.

The original `POST /api/v1/questions` route retains its repository-answer schema. Workflow execution is exposed independently under `/api/v1/workflows`. The React application is served by FastAPI after a Vite production build.
