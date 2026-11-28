# Agent-wise improvements

## P1 Repository Intelligence

The baseline graph builder uses a DiGraph and writes unqualified reference strings as endpoints. Hybrid graph expansion previously skipped symbolic endpoints, sliced unordered neighbors, and reclassified lexical hits as vector hits. The versioned Python index uses a MultiDiGraph with qualified identifiers and typed edges. A known local symbol or unambiguous module import can connect to an indexed chunk. References with incomplete or ambiguous bindings remain explicit graph nodes and are excluded from versioned graph expansion. Test calls can provide related-test edges. The static analysis has no claim of resolution for dynamic dispatch, wildcard imports or runtime mutation.

Versioned artifacts bind the selected Python files, their SHA-256 hashes, artifact hashes and the pinned CodeT5+ model and remote-code revision. Both Requests and Click have independent versioned artifacts. The Click builder excluded `tests/typing` after a Windows-safe path policy rejected a filename containing `password`. Its source and fixture remain intact. The legacy graph and index are retained. Hybrid ranking preserves all origins and the original vector score, retains edge provenance, and breaks ties deterministically. The legacy Requests retrieval aliases are isolated from the versioned reader.

The FastAPI Q&A endpoint uses live Gemma 4 with a structured answer and evidence ID list. The repository benchmark explicitly injects its mock answerer to retain its previous experimental condition. Citation presence and validity are separate from answer correctness.

## P2 Enterprise Knowledge

The existing Agent 2 adapter used HashEmbeddingProvider. Existing named profiles retain that behavior for reproducibility. The open workflow can select a lexical, semantic or hybrid policy catalog. The pretrained BGE encoder uses a pinned revision, a query-only retrieval instruction, CLS pooling and normalized vectors. BM25 and reciprocal rank fusion run locally. Authority takes precedence over version. A conflict between different texts at equal authority and version for the same ID is withheld from planning and surfaced for review when applicable. Each rule keeps original text, section, stable ID and source hash.

Candidate evidence and applicable requirements are separate. Named metadata scopes or explicit requirement IDs must support applicability. Conflict detection covers same-ID version conflicts. It does not establish semantic consistency of arbitrary requirements. No vector database or custom training was added. See the development result JSON for retrieval quality and abstention behavior. [BGE model card](https://huggingface.co/BAAI/bge-small-en-v1.5)

## P3 and P3.5 Planner and assessment

The validator rejects empty summaries or scope, blank executable steps, affected files with no assigned step and ungrounded dependencies. Redirect-specific prompt text was removed from generic generation. The archived redirect blocker still comes from policy and prior review evidence.

Open assessment grounds named targets in actual retrieved chunks. It can propose low-risk exact editorial replacements across different symbols or words when policy applicability and syntactic scope are supportable. It retains unknown and high risk for requests whose compatibility or checks remain unverified. Bounded retrieval and one same-scope fast-to-planned transition are available. A scope proposal still requires a new authorized assessment before widening write access. General inference of cross-file scope and optional model-assisted assessment remain open.

## P4 Coding and repair interface

P4 preserves exact-text edits, original and patched bytes, temporary Git replay, syntax checking and the write allowlist. Successful edits record applicable step IDs, scoped evidence and constraint IDs. Every planned step records its number of edits. The in-process workflow shares one bounded Gemma 4 call budget across planning, review, coding and repair. Repair retains the prior patch identity and the observed test feedback. Read evidence enters through bounded retrieval. Interactive repository exploration and checked creation of new files are still pending. No direct write to a reference snapshot is needed.

## P5 Testing and independent verification

The trusted-host profile admits only the reviewed Requests variants and trusted tests already supported by P5. Docker and Podman were absent from PATH and WSL enumeration was denied. The unsupported runner returns an explicit status without spawning a process. Open custom patches can be inspected but cannot complete through P5 without an approved executable profile. Arbitrary generated tests are outside the current execution policy. Existing proposal syntax checks and held-out feedback redaction remain active.

The Windows timeout path now records timeout before terminating the process, preserves that status if termination checks fail, and ignores potentially partial child reports from timed-out runs. Ordinary missing or malformed completed-run reports are labeled environment errors. The earlier intermittent failure could not be attributed with certainty to one of those cases.

## P6 Integration

The Web UI shows the open task assessment and existing source, policy, plan and result evidence. The default Requests workspace can use the versioned index for open requests while the two fixed P6 demos continue using their original boundaries. This provides an additional entry path for patch proposals. The unsupported isolation state is explicit in the API.

The APIs still bind completed downloads to their snapshot and exact patch and verify pinned archived bytes. The privacy-redacted review ZIP used a separate file hash manifest. Cloudflare dispatch rejects requests containing configured credential values before sending any provider payload. This check is specific to configured provider credentials and is not a complete data loss prevention system.
