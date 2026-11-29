# Isolated testing implementation report

**Status: implementation in progress, 29 November 2026.** This records inspected code and observed checks. It does not certify arbitrary code execution as safe.

## Implemented path

- app/agents/docker_runner.py uses immutable local image ID sha256:3001e0913e0e1ad1d885fc167b9d02866395e1dc4234490d9947b7d93a91a20e, rejects unapproved snapshots and selectors, and never falls back to Windows execution.
- verification/docker_profile.py constructs reviewed Requests and Click source snapshots from verification/docker/source_manifest.json, protects trusted test bytes, and prepares baseline and patched inputs. app/agents/testing_agent.py compares collection and outcomes, treating incomplete checks as unresolved.
- verification/docker/Dockerfile pins the Python 3.11 slim base digest sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 and direct versions: pytest 9.1.1, urllib3 2.5.0, certifi 2025.1.31, idna 3.10, charset-normalizer 3.4.2. Transitive wheel hashes are not pinned.
- P4 creation requires exact handoff scope, a developer-named destination, a verified repository parent, no case-equivalent existing entry, syntax validation, post-change scope verification and independent Git replay. The original repository is a read-only input to P4.

## Observed checks

- Authorized Docker info: Linux x86_64 Engine 29.7.2.
- [Isolation probe](evaluation/docker_isolation_probe_2026-11-29.json): exit 0; UID/GID 65534, zero effective capabilities, NoNewPrivs=1, blocked root write and external connection, no Docker socket or provider keys, memory 536870912 bytes, CPU 100000/100000, PID limit 64, swap max 0.
- [Timeout and cleanup smoke](evaluation/docker_cleanup_smoke_2026-11-29.json): unavailable backend returned unsupported_isolation; tampered snapshot returned blocked; timed test returned timeout; a subsequent Docker listing found no enterprise-p5 containers.
- Complete root pytest on project Python 3.10: **221 passed, 1 skipped**; this includes 14 workflow API tests, controlled creation, scope expansion and P5 checks. Complete nested Agent 2 suite: **128 passed**.
- Frontend tests: **3 passed**. Type checking and production build passed.
- Direct Click baseline Docker smoke completed with the reviewed `test_basic_functionality` check passing. `evaluation/development_click_application_smoke_policy_bound.json` records a synthetic-provider integrated Click run with real Docker baseline, patched and generated acceptance checks: acceptance failed before, passed after; policy AP-1 was verified and P5 passed. The prior separate attempts retain daemon-unavailable, timeout and rejected-proposal outcomes.
- `evaluation/development_live_case_B_2026-11-29.json` records a distinct live Gemma 4 Click patch verified by P4. Docker baseline and patched tests completed; the provider's generated acceptance proposal failed validation, so P5 returned incomplete and did not claim completion.

## Limits and pending checks

FastAPI and React bind Click to its own verified source/index snapshot and reviewed Docker profile. P5 now sends bounded cited source excerpts to the acceptance proposal provider; it preserves the 100 KB disclosure cap and statically filters generated tests. No live Gemma-generated acceptance test has passed validation and independent review. Cleanup after an exception and ordinary failing test still needs explicit verification. The probe establishes properties of one invocation, not absolute container security. The image has no complete hash-verified wheel lock. The original historical archives remain missing; API tests use labeled synthetic fixtures without changing production hash validation.

Reproduction: from the project root run python -m scripts.smoke_docker_fail_closed and .venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_coding_agent.py. Docker commands require access to the Linux daemon. Generated tests must not run on Windows.
