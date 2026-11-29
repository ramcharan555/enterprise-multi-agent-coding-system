# Continuation state — 29 November 2026

## Supervisor demonstration finalization
- Fixed persisted-run repository identity in the React UI. Recent-run selection now uses stored repository metadata; the run panel no longer assumes Requests. Index counts, source previews and snapshot details display only for the selected repository and matching run snapshot. Repository transitions clear prior source and index state, and canceled fetches cannot replace the active context.
- Added frontend identity regression tests and expanded `frontend/tests/current.browser.mjs` across Requests/Click selection, both persisted runs, counts, previews and escalation. A delayed Requests workspace response after switching back to Click did not overwrite Click. Final verification: 5 frontend tests passed, type check passed, production build passed, Chromium smoke exited 0.
- Corrected `evaluation/supervisor_screenshots/human-escalation.png` shows Click, 38 files, 921 chunks and Click snapshot. Preserved the earlier incorrect image as `human-escalation-before-identity-fix.png`.
- Rechecked local token presence, account format, Gemma model configuration, consistent Requests/Click indexes, Docker Linux daemon and pinned image. No new live model calls were made. Existing Planner fixture handoff tests: 4 passed; this is not a live Planner execution.
- Updated `DEMO_GUIDE.md` and created `SUPERVISOR_DEMO_READINESS.md`. All five supervisor scenarios have prior rehearsal evidence. This does not change the incomplete P7 readiness decision below.

## Recovered state
- Git status: modified app/agents/{adaptive_workflow,coding_agent,decision_engine,testing_agent,workspace}.py and app/workflows/engine.py; untracked Docker runner/profile/configuration, smoke scripts, and ISOLATION_READINESS_REPORT.md.
- Git diff stat: 198 insertions, 41 deletions across six tracked files. Untracked files are preserved.
- Prior reports inspected: isolation readiness, pre-evaluation hardening, agent-wise improvements, updated architecture, P7 protocol and dataset manifest. These reports predate the current Docker work and contain stale Docker-unavailable claims.
- The current P4 code has partial create support; P5 has a Docker runner and profile. This continuation changed app/agents/workspace.py, app/agents/coding_agent.py, app/agents/adaptive_workflow.py, app/workflows/engine.py, tests/test_adaptive_workflow.py, tests/test_coding_agent.py and tests/test_workflow_api.py.
- Git status and diff stat required an elevated command because sandbox process creation returned access denied. Node filesystem reads work.

## Completed work package: P4 create boundary
- Authorized create now rejects case-equivalent existing directory entries. Temporary edited and replay snapshots prepare only explicitly authorized parent directories, including initially empty repository parents.
- Added positive create/replay/original-preservation test and negative traversal, absolute/device, existing/case-collision and missing-parent tests.
- Focused P4 suite: 34 passed, 1 skipped under both system Python 3.13 and project .venv Python 3.10.
- Full root suite attempted under system Python 3.13: 8 collection errors from missing dependencies (httpx, networkx, tree_sitter, torch). The project .venv full root attempt later reached collection and stopped on missing declared langchain_openai. A reduced run excluding that module reached 36% before a prolonged silent test and was interrupted; no full count is claimed. Nested Agent 2 full suite from its own root produced no output for several minutes and was interrupted; one lightweight module passed 2 tests.

## Completed work package: bounded scope expansion
- P4 accepts structured expansion requests with file/symbol, repository pointers, insufficiency reason, dependencies, enterprise constraints and updated risk. Legacy bare-path requests still escalate but cannot authorize automatic expansion.
- Trusted workflow logic allows at most three total paths and a single reassessment only when requested paths exactly match detailed records, appear in the developer request, exist in the repository and carry acceptable risk. The adaptive workflow performs fresh source and policy verification on the updated scope.
- Focused adaptive/P4 suite: 57 passed, 1 skipped under project .venv Python 3.10. Changed Python modules passed py_compile.
- A lazy import of versioned_index in app/workflows/engine.py removed a slow networkx import at module load. The workflow API module then ran: 7 passed, 5 failed. The new trusted-expansion test passed. All five failures trace to missing pinned archived output JSON files; replay(A) raises FileNotFoundError for P5_CASE_A_OUTPUT.json. Git has no tracked *OUTPUT.json files. No archive was recreated.
- Read-only elevated Docker info confirmed Linux x86_64 Engine 29.7.2. Existing Docker smoke scripts were inspected but not repeated.

## Completed work package: isolation evidence and documentation
- Authorized Docker daemon: linux x86_64 Engine 29.7.2. Saved a fresh benign probe in evaluation/docker_isolation_probe_2026-11-29.json: UID/GID 65534, zero effective capabilities, NoNewPrivs=1, blocked root write and external connection, no Docker socket or provider keys, requested CPU/memory/PID limits.
- scripts/smoke_docker_fail_closed.py passed with unavailable=unsupported_isolation, tampered=blocked, timeout=timeout; follow-up Docker listing showed no enterprise-p5 containers. Saved evaluation/docker_cleanup_smoke_2026-11-29.json.
- Frontend: 3 tests passed, typecheck passed, production build passed.
- Created ISOLATED_TESTING_IMPLEMENTATION_REPORT.md, FINAL_DEVELOPMENT_PILOT_REPORT.md and P7_READINESS_REPORT.md; updated architecture and README with honest incomplete status.

## Planned create handoff fix
- Found and fixed a remaining P3 plan check that rejected all create actions. Planned create now requires exact authorized destination, request:path marker and retrieved existing-source evidence. Positive/negative handoff tests pass. Focused adaptive/P4 suite: 57 passed, 1 skipped.

## 29 November continuation: dependency and archive work
- Current commit: 33dff1a7432a454364291bf2e238e5e2da092909. The uncommitted work listed above was preserved.
- This machine has Python 3.10 and 3.13, not the previously tested 3.11. The existing .venv uses Python 3.10.11. langchain-openai 1.8.5 and langchain 1.5.2 require Python >=3.11, so installed compatible 1.7.4 and 1.4.10, plus python-dotenv 1.2.4 and required dependencies. requirements.txt now pins those versions by Python marker. Cloudflare suite: 18 passed.
- The first pip attempt failed while updating certifi; restored the package, installed required certifi 2026.11.20, and removed only stale dist-info left by the failed attempt. pip check still reports unrelated incompatibilities in this transferred .venv: missing narwhals, sentence-transformers versus huggingface-hub/transformers versions, and Python-platform support warnings for regex, scikit-learn and scipy. Some OneDrive-backed package reads intermittently returned OSError 22.
- All eight pinned historical *OUTPUT.json files are absent from checkout, Git history and the adjacent enterprise-coding-agent.zip backup. User confirmed no originals are available. MISSING_ARCHIVE_INVENTORY.md records names, hashes and cases. No replacement historical outputs were created.
- Production /options now reports per-demo availability; React disables unavailable replay. Pinned replay integrity remains enforced. tests/workflow_contract_fixture.py provides separately labeled synthetic API data. Entire workflow API suite: 13 passed. Frontend tests: 3 passed; typecheck passed. Production build after these changes is pending.

## Exact next action
Continue the incomplete A–E development pilots with grounded open-request assessment and preserved first outcomes. Click application routing and synthetic-provider Docker integration passed. Local Cloudflare configuration was added by the user; no credential value was printed or recorded. The complete root and nested Agent 2 suites passed. Do not count missing archives as historical evidence or run held-out comparisons before independent sealing.

## Completed work package: Click repository binding
- All 38 Click versioned-index source hashes differed from the transferred checkout because Git materialized CRLF. Each normalized LF file matched the pinned index. scripts/materialize_click_snapshot.py created a separate .workspace/verified-click-lf copy and verified the entire index; the original repositories/click-8.1.8 tree was not changed.
- Static registered Requests/Click repository IDs now bind workspace inventory, source preview, versioned Click index, Q&A service, adaptive workflow root, P4 capture, Docker profile and persisted run identity. The Click Docker profile can use the pinned versioned LF manifest; its prior CRLF direct-smoke profile remains available.
- Click workspace check: 38 files, 921 chunks, consistent index, zero stale files. Click Docker profile prepared 18 reviewed files and admitted the snapshot. Q&A retrieval for a Click Context query returned three Click core.py paths.
- Workflow API suite: 14 passed. Frontend tests: 3 passed; typecheck and production build passed. The React UI has a Requests/Click selector and disables unavailable archived demos.
- No .env file or CLOUDFLARE_API_TOKEN environment value is present on this machine. Live Gemma execution has not been attempted.

## Remaining work
1. A–E live pilots remain incomplete. First live A and C–E requests escalated at assessment; B reached P4 and Docker but P5 rejected the generated acceptance proposal. First F request correctly escalated without unsafe execution. Improve only the grounded assessment and acceptance integration needed for these cases; preserve first attempts.
2. Verify live bounded repair, creation and scope expansion in integrated workflows. Complete optional Chromium smoke and Docker exception cleanup if feasible.
3. Obtain independent reviewer-authored task oracles and sealing; no held-out run before approval. Draft reviewer package is at evaluation/reviewer_package/.

## Important paths
- app/agents/coding_agent.py, app/agents/workspace.py, app/agents/testing_agent.py, app/agents/docker_runner.py
- app/workflows/engine.py, verification/docker_profile.py, verification/docker/
- P7_EXPERIMENT_PROTOCOL.md, P7_DATASET_MANIFEST.md

No credentials recorded. Do not commit, push, overwrite evidence, or modify source snapshots.

## Completed work package: integrated Click P5 synthetic smoke
- Docker Desktop was initially stopped. The first Click application smoke preserved `unsupported_isolation` in `evaluation/development_click_application_smoke.json`. After starting the installed daemon, a second run preserved baseline/patched 30-second timeouts in `evaluation/development_click_application_smoke_docker.json`; a direct Click baseline later completed in about 29 seconds. The application now uses a bounded 90-second Docker runner timeout. No test container remained after timeout.
- The initial generated acceptance context contained the entire 114,748-byte Click core.py file and was blocked by the 100 KB disclosure cap. P5 now supplies bounded excerpts from cited original-source lines. A focused unit test covers the bound. A separate run preserved the accepted Docker baseline/patched checks and a rejected synthetic `__doc__` assertion; P5's static filter now permits only that single read-only dunder attribute, with a focused rejection test for `__dict__`.
- The successful integration record is `evaluation/development_click_application_smoke_policy_bound.json`: registered Click snapshot `1c44f007f6992321b0fcbaee269f55a405c1c680d3e975e7357edc290d560c5a`, fast route, synthetic edit and test proposals, verified patch `bbb20548a0d9c37cf345833c1364ccb04d8cc46f2152e071803f469e4d9ae8ed`, Click test unchanged pass, generated acceptance fail-before/pass-after, AP-1 policy verified by that check, Docker Linux image `sha256:3001e0913e0e1ad1d885fc167b9d02866395e1dc4234490d9947b7d93a91a20e`. P5 status `passed`, eligible for completion. This is synthetic-provider integration evidence, not a live Gemma pilot.
- P5 plus workflow API focused suite after excerpt fix: 29 passed. Two additional excerpt/dunder tests passed. The complete root suite later passed 221 with one skip. Local Cloudflare configuration was then added by the user; no credential was printed or recorded.

## Completed work package: regression, live attempts and draft reviewer package
- Complete root pytest: 221 passed, one Windows symlink skip in 364.80 seconds (`evaluation/regression_root_verbose_2026-11-29.txt`). Complete nested Agent 2 pytest: 128 passed in 48.00 seconds (`evaluation/regression_agent2_2026-11-29.txt`). The earlier interrupted root attempts remain separately logged and are not counted as passes.
- The user configured local `.env`; presence and account format were checked without printing secrets. `evaluation/development_live_case_A_2026-11-29.json` records a novel combined Requests docstring request safely escalated by conservative assessment before coding. `evaluation/development_live_case_B_2026-11-29.json` records live Gemma Click fast-path patch verification, completed Docker baseline/patched checks, then incomplete P5 because the generated acceptance proposal failed static validation. `evaluation/development_live_case_F_2026-11-29.json` records correct human-assisted escalation of an ambiguous Click request before planning/coding/testing. These first attempts were not overwritten or rerun for a favorable result.
- `evaluation/reviewer_package/` contains candidate manifest, B1–B5 protocol and policy-source copies with draft hashes and sealing instructions. It explicitly lacks independently authored evaluator tests, reference outcomes and sign-off; it is not sealed and no held-out comparison ran.
- First C, D and E application attempts are preserved in `evaluation/development_live_case_{C,D,E}_2026-11-29.json`. Each selected human-assisted and stopped before Planner, P4 and P5 because the conservative open-request assessor cannot establish grounded scope for cross-file, creation or behavioral work.
- Optional Chromium smoke loaded the current UI, observed a verified index and unavailable archive labels, then stalled in Playwright while selecting Click. The full browser smoke is incomplete. The loopback server was stopped. Frontend unit tests, type checking and production build passed after UI copy changes; workflow API suite passed 14 after the isolation label change.
