# Updated system architecture

## Entry points

- FastAPI serves repository Q&A and the P6 workspace. Live Q&A uses Gemma 4 with explicit source IDs from repository retrieval.
- Workflow requests use P6's existing SQLite state, event history, conditional human actions and artifact checks. Open Requests changes are bound to the verified versioned index. The Requests demo profiles and legacy index remain available for reproducibility.
- The versioned index CLI accepts an explicit Python source root, output directory, source layout prefix and excluded directories. Requests and Click have separate indexes. A static registry binds each FastAPI/UI repository choice to its source snapshot, index, graph, retrieval service, P4 workspace, Docker profile and persisted run identity. The public source browser and Q&A accept only these registered IDs.

## Evidence and execution

```mermaid
flowchart LR
  R[Verified Python snapshot] --> I[Versioned chunks, vectors and typed graph]
  U[Developer request] --> Q[Repository retrieval and policy search]
  I --> Q
  P[Scoped and versioned policy requirements] --> Q
  Q --> A[Conservative task assessment]
  A -->|Evidence and risk allow| G[Fast specification or validated plan]
  A -->|Missing evidence or unsafe scope| H[Human escalation]
  G --> C[Scoped exact-text patch and replay]
  C -->|Approved trusted profile| T[Baseline and patched checks]
  C -->|Isolation unavailable| H
  T -->|Trusted regression| F[Bounded repair]
  F --> T
  T -->|All required checks pass| D[Verified patch and report]
```

Versioned retrieval resolves only conservative static relationships. The manifest binds chunk and vector payloads to source bytes and model revision. Typed graph edges survive alongside multiple relationships targeting the same symbol. Lexical, vector and graph provenance can coexist. Policy retrieval selects candidates before attaching applicable requirements. No semantic ranking score alone authorizes a change.

The provider starts with one per-workflow call ceiling. A failed or indeterminate required check remains unresolved. Changes to a reviewed scope require new adaptive assessment. Archive replay uses original file hashes, and sanitized external exports retain separate identity. Reference repositories are read-only inputs.

## Operating boundary

The supported P6 application remains a loopback, single-process developer workspace. Historical trusted-host Requests profiles remain restricted to their pinned cases. Open Requests and Click requests use a pinned Linux Docker backend when a reviewed profile admits the source and tests; unavailable isolation fails closed. The current controls support controlled development measurements, with P7 comparisons contingent on a sealed held-out set and an approved execution environment.

## In-progress pre-evaluation hardening (29 November 2026)

Open Requests and Click requests can select reviewed Docker profiles when the pinned Linux image and daemon are available. P5 compares baseline and patched results in separate restricted containers, with no Windows execution fallback. Click uses a separate verified LF snapshot because the transferred checkout materialized CRLF while the pinned versioned index hashes LF bytes. The original source tree and index were not modified. A synthetic-provider application smoke passed real Click retrieval, patch verification, fail-before/pass-after acceptance and policy verification. A live Gemma Click request reached P5 but remained incomplete after test-proposal validation.

P4 now distinguishes modify and explicitly authorized create operations. Creation checks repository-relative paths, verified existing parents, reparse points and case-equivalent destination collisions, then validates syntax and replays the deterministic Git patch against a separate original snapshot. Structured scope-expansion requests are reassessed by trusted orchestration only within developer-named existing files and a bounded risk and file count; other requests escalate.

See ISOLATED_TESTING_IMPLEMENTATION_REPORT.md and P7_READINESS_REPORT.md for observed probe results and remaining integration and evaluation blockers. The earlier operating-boundary paragraph describes the pre-Docker baseline.
