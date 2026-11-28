# Updated system architecture

## Entry points

- FastAPI serves repository Q&A and the P6 workspace. Live Q&A uses Gemma 4 with explicit source IDs from repository retrieval.
- Workflow requests use P6's existing SQLite state, event history, conditional human actions and artifact checks. Open Requests changes are bound to the verified versioned index. The Requests demo profiles and legacy index remain available for reproducibility.
- The versioned index CLI accepts an explicit Python source root, output directory, source layout prefix and excluded directories. The Requests and Click indexes are separate artifacts. Click is available to the retrieval factory and development evaluator. The public P6 repository browser remains scoped to Requests.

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

The supported P6 application remains a loopback, single-process developer workspace. P5 trusted-host behavior stays restricted to the pinned Requests profiles, and general isolated execution reports unsupported. The current controls support controlled development measurements, with P7 historical comparisons contingent on a sealed held-out set and an approved execution environment.
