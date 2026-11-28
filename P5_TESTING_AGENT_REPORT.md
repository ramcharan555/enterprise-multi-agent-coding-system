# P5 Testing Agent — independent verification and bounded repair

**Date** 28 November 2026 · **Base** `4a80a594f090d10be9d612fa2945318db2044e31` plus existing uncommitted work · **Target** vendored Requests

## Architecture and research rationale

P5 sits after an eligible adaptive P4 handoff. It validates patch provenance, reconstructs the diff from typed edits on the original bytes, verifies exact replay and the changed-file manifest, then compares separately executed original and patched tests. A previously passing trusted test that fails after the patch supplies evidence for at most two repair cycles. Each repair allows one P4 coding attempt. The Testing Agent reruns the required baseline and patched checks against each eligible revision.

- SWE-bench distinguishes tests that should change from fail to pass from tests that should stay passing, and treats missing required outcomes as failures. P5 uses that distinction and retains baseline failures separately. The docstring case has an editorial acceptance assertion alongside a passing behavioral regression. [SWE-bench evaluation procedure](https://arxiv.org/html/2310.06770v3#A4)
- Agentless separates localization, repair and patch validation. P5 reuses the repository graph and P4 rather than giving the model a general command interface. [Agentless](https://arxiv.org/abs/2407.01489)
- SWE-agent studies repository interactions through a dedicated interface. OpenHands describes sandboxed agent execution. P5 uses an explicit test-command boundary and declines broader execution without an appropriate backend. [SWE-agent](https://arxiv.org/abs/2405.15793) · [OpenHands](https://arxiv.org/abs/2407.16741)
- TestGen-LLM filters suggested tests for measurable improvement. P5 screens syntax, scope, evidence and dependencies, and requires observed discrimination before crediting acceptance coverage. A filtered proposal remains unexecuted without approved isolation. [TestGen-LLM](https://arxiv.org/abs/2402.09171)
- Reflexion uses feedback over prior trials without changing model weights. P5 sends concrete regression evidence back to the existing P4 model with the previous patch identity and unchanged scope. No fine-tuning is involved. [Reflexion](https://arxiv.org/abs/2303.11366)

## Test selection, integrity and policy evidence

`verify_handoff()` checks the adaptive and P4 gates, handoff and patch digests, current scoped repository hashes, evidence ranges, matching source and policy references, required plan validation, test inventory, and canonical patch replay. A changed path is admitted only if P4's exact-text operations reproduce the submitted diff and independently recomputed manifest. Product patches that alter tests or test infrastructure are rejected. This implementation has no authenticated workflow for authorizing a change to protected tests.

`select_checks()` combines the trusted profile's required checks, graph relationships for cited chunks, and model-suggested names that exactly match approved pytest selectors. The harness then records actual collected cases, including parametrizations. `full=True` selects the full **trusted profile inventory**. It does not run the entire vendored Requests suite. The `Check` contract records whether the expected transition is pass-to-pass or fail-to-pass and whether details may be sent to P4. Missing suggestions, changed collection or skips, skipped required tests and baseline defects prevent completion. Held-out failures block repair feedback to avoid disclosing their details.

Applicable rules retain IDs, original source paths and linked checks with status `verified_by_check`, `failed`, `not_verified`, `uncertain` or `reviewed_not_executable`. The Requests profile also verifies the exact criterion and original sourced rule before execution. A live patch that is outside the reviewed profile remains ineligible even if its JSON or scope check passes.

The optional proposal model uses the existing structured-output interface and can make one proposal from the original source, requirements and evidence when trusted coverage is missing. Candidate Python is screened and stored separately from the patch, with no execution in trusted-host mode. Test output uses distinct statuses for blocked execution, timeouts, collection/dependency errors, implementation defects, and baseline defects. The repair feedback contains the failing test ID, sanitized assertion/traceback, expected versus observed behavior, original handoff and prior patch hash. A changed handoff or an unverified repair terminates the repair path.

## Execution environment and safety

Docker and Podman were unavailable. WSL distro enumeration returned access denied. The implemented backend is **trusted host execution** and is unavailable for arbitrary model-generated code or arbitrary acceptance tests.

The Requests demo profile pins 23 copied source and test/helper files by aggregate SHA-256 of their newline-normalized contents. It also fixes the project-authored test file and the small reviewed edit variants in code. Both variants must match an admitted complete byte manifest after newline normalization. The child starts from a separate temporary snapshot with a fixed Python command, validated pytest selectors, disabled plugin autoload and repository conftest, and an allowlisted environment with no provider credentials. Its Python audit hook denies network and child process operations, rejects `.env` opens, and restricts file opens to the snapshot and read-only interpreter/dependency prefixes. It does not provide kernel filesystem, memory or CPU isolation. Project-root files and credentials are excluded from the copied tree. Timeout termination uses the process group on POSIX or `taskkill /T /F` on Windows, with a direct-kill fallback. Test counts, file bytes, wall-clock timeout, and retained output lengths are bounded. Tests are trusted in advance, and timeouts never count as passing tests.

Sandboxed capability inspection, Python version, dependency versions and commands are independent of the saved model outputs. During harness preflight, pytest's default capture and logging plugins attempted to open the Windows null device, which the guard rejected. Disabling those plugins allowed the trusted runs to proceed while parent-side stdout/stderr capture remained active.

## Files

| File | Purpose |
| --- | --- |
| `app/agents/testing_agent.py` | Handoff revalidation, discovery, comparison, policy mapping, acceptance proposal screening and repair. |
| `app/agents/test_runner.py`, `app/agents/trusted_pytest.py` | Child process control, copied snapshots, safe selector interface, pytest collection/results and audit hooks. |
| `app/agents/coding_agent.py`, `app/agents/orchestrator.py` | Opt-in end-to-end P5 integration and one-call P4 repair using the original adaptive decision. |
| `verification/requests_profile.py`, `verification/requests_checks.py` | Review-pinned demo execution profile and independent assertions. |
| `demo-corpus/testing/verification-policy.md`, `scripts/demo_testing_agent.py` | Project-authored policy and separate A–F experiments. |
| `tests/test_testing_agent.py` | Deterministic verification, provenance, safety and repair regression tests. |
| `README.md`, `.gitignore`, `P6_HANDOFF_CONTRACT.md` | Reproduction, local artifact retention and downstream interface. |

## Actual demonstrations

Counts are **passed / failed / skipped / error**. These are real targeted pytest outcomes, with fixture or live model provenance identified separately. A baseline acceptance failure is expected for an unmet requirement. No test was removed or changed between each original/patched pair.

| Case | Baseline | Patched | Outcome |
| --- | --- | --- | --- |
| [A](P5_CASE_A_OUTPUT.json) · Existing live P4 docstring patch | 2 / 1 / 0 / 0 | 3 / 0 / 0 / 0 | Editorial acceptance passed. Existing `test_request_url_handles_leading_path_separators` stayed passing. Zero Planner or new model calls. |
| [B](P5_CASE_B_OUTPUT.json) · Live Requests ASCII predicate patch | 4 / 1 / 0 / 0 | 5 / 0 / 0 / 0 | Real Gemma 4 changed the type assertion into a False guard. The non-string acceptance test passed and the three existing `test_unicode_is_ascii` cases remained passing. The exact reviewed variant was admitted for execution. |
| [C](P5_CASE_C_OUTPUT.json) · Bounded repair | 4 / 1 / 0 / 0 | First 4 / 1 / 0 / 0, final 5 / 0 / 0 / 0 | The faulty fixture passed the new non-string assertion but regressed the previously passing ASCII-string case. P5 sent this real regression to P4. One simulated repair passed replay and all checks. |
| [D](P5_CASE_D_OUTPUT.json) · Pre-existing failure | 2 / 2 / 0 / 0 | 3 / 1 / 0 / 0 | The deliberately failing trusted fixture failed in both snapshots. Classified as a baseline defect, with zero introduced failures, no repair and no completion. |
| [E](P5_CASE_E_OUTPUT.json) · Archived downgrade | No run | No run | Known contradiction remains blocked before coding or testing. |
| [F](P5_CASE_F_OUTPUT.json) · Safety | Timeout, no completed tests | Timeout, no completed tests | Rejected an unsafe selector, a credential-reading test proposal and a protected-test edit. Both slow trusted runs timed out at the configured two-second budget. |

Case B made one new live coding call, **3,120.4 ms** and **1,259 input + 95 output = 1,354 tokens**. A reused its earlier P4 generation measurement. C used no remote calls, and no live acceptance generation was needed for the admitted profiles. End-to-end P5 wall time was **1,790.2 ms** for A, **1,844.9 ms** for B, **4,244.4 ms** for C, **1,850.7 ms** for D, and **4,332.4 ms** for F. The JSON files retain individual commands, dependency versions and timing.

The B and C final patches have the same SHA-256 `4b3b9c21ccda6185c46da5e34a808a14515900484b8217c32ea9e69f4507a982`. The [A](P5_CASE_A_FINAL.patch), [B](P5_CASE_B_FINAL.patch), and [C](P5_CASE_C_FINAL.patch) verified patches were saved separately. The C artifact includes the faulty-patch identity, full original and faulty test outcomes, sanitized feedback, and repaired result. F stores the rejected test proposal with its disposition. The earlier P3/P4 artifacts retained their fingerprints, the vendored-source diff was empty, and no index rebuild was performed. Artifact content was checked for absence of the configured Cloudflare credential values.

All three saved final patches matched their verification JSON and recorded SHA-256. The existing index contains 716 unique chunk IDs and 716 vectors with identical IDs. Every chunk ID is present in the graph, which also stores 887 additional nodes.

## Regression results

| Suite | Passed | Failed | Skipped | Duration |
| --- | ---: | ---: | ---: | ---: |
| P5 tests in isolation | 15 | 0 | 0 | 16.02 s |
| Targeted agent and provider regressions | 126 | 0 | 1 | 22.13 s |
| Complete root suite | 191 | 0 | 1 | 226.67 s |

The skipped case in both broader runs was the native Windows symlink test. The targeted and root commands used the project virtual environment, offline model caches and four threads for OpenMP and MKL.

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& $py -m pytest -q -p no:cacheprovider tests/test_testing_agent.py tests/test_coding_agent.py tests/test_adaptive_workflow.py tests/test_plan_reviewer.py tests/test_cloudflare.py tests/test_planner.py tests/test_router.py tests/test_orchestrator.py
& $py -m pytest -q -p no:cacheprovider
git diff --check
git diff --exit-code -- repositories/requests
```

The six demo invocations are documented in the [README](README.md#independent-patch-verification-p5). A through F were executed individually with `--case` using the project root for their saved artifacts. The README uses a fresh output directory for reproductions.

## Readiness and limits

**P5 COMPLETE — READY FOR P6 for the verified, trusted-profile workflow.** A and B demonstrated conditional autonomous completion with real tests after genuine patch generation. C demonstrated failure attribution, bounded repair and retesting. D–F demonstrated that baseline failures, a known policy blocker and timeouts do not produce completion. Deployment, arbitrary generated-test execution, full host resource isolation and general approval of unseen patches remain outside this verified local configuration. The results are targeted evidence, not an exhaustive Requests regression or enterprise compliance claim.
