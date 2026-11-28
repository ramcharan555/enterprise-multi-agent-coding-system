# Pre-evaluation hardening

## Ordered implementation checklist

1. Establish the regression baseline, record the installed environment and pin the observed model revision.
2. Produce a separate index format with source binding, typed edges, deterministic retrieval and legacy readers.
3. Add opt-in semantic policy retrieval and measure it on development queries.
4. Harden plan validity and assess open requests conservatively against retrieved evidence.
5. Connect coding and independent testing within the existing authorization and isolation boundaries.
6. Expose evidence and unsupported execution states through P6, while preserving replay integrity.
7. Freeze the protocol and development cases before any held-out comparison.

The original Requests source, baseline index and P3–P6 evidence are retained. Docker and Podman were absent from PATH. WSL enumeration returned access denied, so arbitrary generated code remains outside the verified trusted-host runner.

## Environment and baseline

Work started on `main` at `4a80a594f090d10be9d612fa2945318db2044e31` with tracked modifications and untracked implementation, reports and artifacts from P1–P6. The archive-only inspection guide was read from the previous review ZIP. All 159 checked baseline files, covering the Requests snapshot, original index and prior experimental evidence, matched the original SHA-256 values in that ZIP's manifest.

The host reported 16 logical Intel processors, 16,873,545,728 bytes of RAM and 280,515,125,248 free bytes on the workspace drive at inspection. Python was 3.11.9 and Node.js was 24.14.1. CIM processor and memory queries were restricted. The reported memory and processor values came from Windows process APIs. No system configuration was changed. `pip check` reported no broken requirements. `requirements-pre-evaluation.txt` pins observed direct dependencies, including NumPy, NetworkX, Torch, Transformers and Pydantic. It is a Windows development requirements file. A clean reinstall and fully hashed transitive lock are pending.

| Verification | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Baseline root pytest | 202 | 0 | 1 |
| Hardened focused graph, retrieval, policy and workflow regressions | 135 | 0 | 1 |
| Hardened root pytest | 206 | 0 | 1 |
| Nested Agent 2 with its optional dependencies | 128 | 0 | 0 |
| Frontend regression tests | 3 | 0 | 0 |
| Chromium workspace smoke | 1 | 0 | 0 |

The native Windows symlink test was skipped. Frontend type checking and Vite production build succeeded. The P5 timeout classification failure recorded during P6 did not recur in the baseline or hardened runs. The timeout handling now preserves a recorded timeout when process termination reports an error and ignores partial child results after a timeout. No particular cause is asserted for the earlier intermittent failure.

The nested Agent 2 suite initially had four collection errors because DOCX, PDF and LlamaIndex dependencies were absent. Running the dependency-light subset exposed four failures caused by eagerly instantiating optional loaders that were unavailable. The pipeline now constructs only the selected loader and reports a missing dependency for that document kind. The dependency-light rerun passed 116 tests, with one HTML ingestion test deselected and five dependency-specific test modules excluded. With isolated optional packages, the complete nested suite passed 128 tests with one Starlette alias deprecation warning. The existing virtual environment was unchanged. The four observed optional versions are in `requirements-agent2-pre-evaluation.txt`.

## Confirmed audit findings and changes

The [agent-wise report](AGENT_WISE_IMPROVEMENT_REPORT.md) records the supporting code paths. The baseline graph had symbolic endpoints and the original DiGraph could store only one edge per pair. The active hybrid engine overwrote lexical origin and took unordered neighbors. The new index uses typed parallel edges and conservative static resolution. Legacy graph and index formats remain readable.

The working-tree Agent 2 adapter used hashed vectors. The hardened open workflow supports a local BGE encoder or BM25 by explicit configuration, retains scoped rule provenance, and abstains from attachment without applicability evidence. The generic Planner prompt contained a redirect-specific clause. This was removed, and executable plan validation now rejects missing scope, descriptions, IDs and step-to-file coverage.

Open intake formerly constructed an empty task assessment unless a fixed profile was selected. The new path uses the verified Requests index and can reach P4 for a grounded exact editorial change. The UI displays the assessment. General scope expansion remains a reauthorization boundary. The P5 runner still trusts only its pinned Requests fixtures and now reports unsupported isolation for a custom verification scope. The backend uses Gemma 4 and applies the provider disclosure check before sending a prompt. One shared model-call ceiling bounds coding, planning, review and repair for an eligible run.

## Versioned indexes and pilot

| Index | Indexed Python files | Chunks and vectors | Internal CALLS / IMPORTS / INHERITS_FROM / TESTS edges |
| --- | ---: | ---: | --- |
| Requests v2 | 37 | 752 | 524 / 185 / 40 / 180 |
| Click v2 | 38 | 921 | 534 / 189 / 42 / 141 |

The Requests baseline remains at 716 chunks and vectors. New manifests record file digests, immutable artifact hashes and CodeT5+ revision `d9f3a534af4252f04b10cd9f78e05037542d10f6`. The first Click indexing attempt failed because `tests/typing/typing_password_option.py` fell under the existing protected-path rule. The second build explicitly excluded `tests/typing` from its scope and retained the complete downloaded source tree unchanged. Click is pinned to 8.1.8 at commit `934813e4d421071a1b3db3973c02fe2721359a6e`.

The initial development pilot run stopped on an invalid JSON quote in the DEV-01 prompt. After escaping the quotes, the five-task development pilot completed. Its four labeled symbol/file targets were retrieved. The unlabeled ambiguous case proposed no target files. Among the five expected applicable policy labels, lexical recovered four, while semantic and hybrid each recovered five. All three attached zero extra applicable requirements. Lexical and hybrid surfaced an unrelated RS-3 candidate for the Click policy query and withheld it from applicability. The same-authority AP-1 conflict fixture produced a conflict and withheld that rule. These numbers describe labeled development policy attachment and retrieval, without a claim of verified code resolution.

The development threshold sweep retained all five relevant semantic candidates at 0.55, 0.60, 0.65 and 0.70. Extra candidates numbered 12, 2, 0 and 0 respectively. For opt-in semantic modes, 0.65 is the provisional default, the lowest tested threshold that retained all expected candidates with no extras on this development set. The lexical, semantic and hybrid comparison above uses the first recorded 0.60 setting. See [pilot results](evaluation/development_pilot_results.json) and [calibration](evaluation/development_calibration_results.json).

The first live Q&A test returned no citations. After requiring a structured evidence ID list and checking it against the supplied context, the live endpoint returned HTTP 200 with two valid supplied IDs. The compound live test then stopped on the same development JSON parse error before submitting a workflow. Live generation and independent executable verification remain separate result fields.

The corrected live open-request smoke used the Requests v2 snapshot and the previously unseen DEV-01 text. The deterministic assessment selected low risk and the fast path. Gemma 4 made one observed call under a six-call ceiling and returned a P4-verified patch. P6 recorded `unsupported_isolation` and ended at `awaiting_human`. No patched tests ran. [Live open-request result](evaluation/development_live_smoke.json)

## Reproduction

From the project root in the existing environment:

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m pip check
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& $py -m pytest -q -p no:cacheprovider
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

To reproduce the complete nested suite using isolated optional packages:

```powershell
& $py -m pip install --target .workspace/pre-evaluation-agent2 -r requirements-agent2-pre-evaluation.txt
$agent2Deps = (Resolve-Path '.workspace/pre-evaluation-agent2').Path
Push-Location agent-2-workspace/our-agent-2
$savedPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = $agent2Deps
    & '..\..\.venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider
} finally {
    $env:PYTHONPATH = $savedPythonPath
    Pop-Location
}
```

For a new evaluation environment, create a separate Python 3.11 virtual environment and install `requirements-pre-evaluation.txt`. To fetch BGE before enabling offline mode, set `HF_HOME` to `.workspace/models` and run the following in that environment.

```powershell
$env:HF_HOME = Join-Path (Get-Location) '.workspace\models'
@'
from huggingface_hub import snapshot_download
snapshot_download("BAAI/bge-small-en-v1.5", revision="5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
                  allow_patterns=["config.json", "model.safetensors", "tokenizer.json",
                                  "tokenizer_config.json", "special_tokens_map.json", "vocab.txt"])
'@ | & $py -
```

Use a clean directory name for every index rebuild and every new pilot result. The builder refuses to overwrite an existing index. The live Requests open workflow uses `data/requests-v2` and verifies it before and after assessment and coding. Populate the CodeT5+ cache at the pinned revision and load the public BGE files into `.workspace/models/hub` before using offline semantic or hybrid mode. The encoder revision is `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`. Set `WORKFLOW_POLICY_MODE=hybrid` explicitly in the backend process to choose the semantic hybrid path. The default open workflow uses lexical retrieval. The P6 demonstration profiles retain their original policy provider.

```powershell
& $py -m app.repository.versioned_index repositories/requests data/requests-v2-copy
& $py -m app.repository.versioned_index repositories/click-8.1.8 data/click-v2-copy --exclude tests/typing
& $py -m evaluation.pre_evaluation_pilot evaluation/development_repeat.json
```

## Readiness decision

**PRE-EVALUATION HARDENING INCOMPLETE — BLOCKERS REMAIN**

General isolated behavioral verification is unavailable. Generalized file creation, interactive read-only exploration, authorized scope expansion and model-assisted assessment remain pending. The public workflow workspace still supports Requests. Click portability is demonstrated in the indexing and retrieval pipeline. The protocol defines B1–B5, ablations and candidate slots, but the held-out tasks lack a sealed, independently verified set of historical snapshots and behavioral oracles. No comparative P7 evaluation ran. See the [protocol](P7_EXPERIMENT_PROTOCOL.md), [dataset manifest](P7_DATASET_MANIFEST.md) and [updated architecture](UPDATED_SYSTEM_ARCHITECTURE.md).
