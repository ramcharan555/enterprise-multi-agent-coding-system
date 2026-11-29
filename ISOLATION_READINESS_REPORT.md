# Isolation readiness report

**Inspected:** 28 November 2026. **Recommendation: B — Docker Desktop is installed but requires configuration or repair.** Approved isolated execution is **not currently feasible**. Neither Docker context reaches a daemon, and WSL distribution enumeration is denied. This does not establish a hardware limitation.

## Actual local environment

All commands were read-only. No container, generated code, installation, service change, or administrative action was attempted.

| Check | Finding |
| --- | --- |
| Windows | Kernel version `10.0.26300.9974` from `ver`. Edition is unverified: CIM and `systeminfo` return access denied. |
| CPU | 13th Gen Intel Core i5-13450HX from processor registry; 16 logical processors from `%NUMBER_OF_PROCESSORS%`. Physical core count could not be verified with accessible queries. |
| RAM | 15.69 GiB (about 16.84 GB) installed, via .NET `Microsoft.VisualBasic.Devices.ComputerInfo`. |
| Disk | Workspace drive `C:`: 33.8 GiB free of 452.98 GiB; `G:`: 3.37 GiB free of 15 GiB, via .NET `DriveInfo`. |
| Hardware virtualization | Unverified. WSL CLI and `vmcompute` registry entry exist, but do not prove firmware virtualization is enabled. CIM and `systeminfo` deny access; Windows optional-feature queries require elevation. Device Guard `EnableVirtualizationBasedSecurity=1` is a configuration flag, not a runtime proof. |
| Docker Desktop | Installed under `%LOCALAPPDATA%\Programs\DockerDesktop` and listed in HKCU uninstall registry. `com.docker.service` is not registered under that name. |
| Docker CLI | Available, version 29.7.2, Windows/amd64. Selected context: `desktop-linux`. |
| Docker daemon | Unavailable. `docker version` reports missing `dockerDesktopLinuxEngine` pipe; `docker --context default version` reports missing `docker_engine` pipe. |
| WSL | `wsl.exe` present; WSL 3.0.5.0, kernel 6.18.58.1-1, WSLg 1.0.79. |
| WSL distributions | Unknown. `wsl --status` and `wsl --list --verbose` both return `Wsl/EnumerateDistros/Service/E_ACCESSDENIED`. |
| Linux containers | Cannot currently execute through either inspected Docker context because no daemon endpoint exists. No container was run. |
| Other engine | Podman absent from PATH. |

The prior hardening reports said Docker was absent from PATH; that is stale for this inspection. A read-only `docker desktop status` probe failed attempting to create a log under `%LOCALAPPDATA%\Docker\log\host` with access denied and was stopped. Whether Desktop can start in a normal user session remains unknown. The command runner's default PowerShell invocation also failed at process creation; equivalent checks were performed through `cmd.exe`.

## Exact repository blocker

I reviewed `PRE_EVALUATION_HARDENING_REPORT.md`, `AGENT_WISE_IMPROVEMENT_REPORT.md`, `UPDATED_SYSTEM_ARCHITECTURE.md`, `P5_TESTING_AGENT_REPORT.md`, and `P7_EXPERIMENT_PROTOCOL.md`, plus the implementation.

1. `app/workflows/engine.py` creates `TestingAgent(RequestsProfile(profile))` only for named Requests templates. An open request has `profile=None` and therefore no tester.
2. After a verified open-request P4 patch, `execute()` explicitly calls `UnsupportedTestRunner().run({}, [])` and sets `TestingResult(status='incomplete', failure_category='unsupported_isolation')`.
3. `app/agents/test_runner.py` returns that status without spawning a process. `app/workflows/api.py` exposes the reason; `verified_patch()` refuses completion without passed baseline and patched P5 runs.

For named demos, `app/agents/testing_agent.py` revalidates handoff, source digests, exact patch replay, scope and protected test paths. `verification/requests_profile.py` admits only a pinned Requests source/test manifest and a few reviewed byte variants, with exact criterion and policy matching. `TrustedTestRunner` checks profile admission, selectors and bounds, then runs original and patched temporary snapshots separately. Its child uses a fixed pytest command, minimal environment, plugin restrictions, a Python audit hook, timeout termination and bounded output. These are controls for pre-reviewed code, **not OS isolation** or permission to run arbitrary patches. Generated test proposals are statically filtered and recorded as `not_executed`. There is no general container backend, Dockerfile or Compose configuration in the application/verification tree. The existing requirements files describe the Windows development environment, not a pinned Linux execution image.

P5 compares pass-to-pass and fail-to-pass outcomes, collection, skips and dependency environment; incomplete checks cannot pass. Repair feedback excludes protected held-out failures. P7 additionally requires sealed historical snapshots and independent held-out oracles, which are not yet ready.

## Safest backend and implementation work

First diagnose the installed Docker Desktop Linux engine in an authorized normal user session. Confirm WSL access, virtualization, daemon reachability and Linux engine type. If it starts, use a **separate fail-closed container runner** behind the current test-runner interface. Keep the trusted-host admission checks unchanged.

| Requirement | Needed change |
| --- | --- |
| Original and patched snapshots | Revalidate P4 provenance and exact replay; materialize two immutable snapshots from the same pinned source manifest. Use identical image, dependencies, commands and evaluator version. Never mount the live workspace or Git metadata. |
| Requests and Click profiles | Create explicit versioned profiles with source commit/digest, Python version, approved test inventory, expected baseline transitions and acceptance criteria. Retain the existing Requests trusted profile separately. Click indexing does not establish test readiness. |
| Dependencies | Build a reviewed Linux Python image in advance from pinned, hash-verified dependencies; pin image digest. Allow network only for this trusted build. Test runs must use the prebuilt image and offline dependencies. |
| Network | Use `--network none`; exclude host networking, Docker socket and package installation during tests. |
| Privileges | Fixed non-root UID/GID, dropped capabilities, `no-new-privileges`, read-only root filesystem, restricted tmpfs, no host PID/IPC/devices/privileged mode, read-only source and separate bounded output. Verify effective settings. |
| Resources | Docker CPU, memory/swap and PID caps, output/file caps where supported, plus parent wall-clock timeout. OOM and timeout are incomplete outcomes. |
| Independent tests | Seal and hash evaluator tests and oracles outside indexed/model-visible source; mount read-only only for evaluation. Prevent patch edits and repair feedback leakage. |
| Credentials | Explicit minimal environment; no provider secrets, `.env`, user home, Docker config, host workspace or secret mounts. Preserve current disclosure checks. |
| Results | Collect bounded stdout/stderr, structured pytest outcomes/collection and exit/timeout/OOM metadata, bound to source, image, lock and evaluator digests. Check collection equality. |
| Cleanup | Label each container; force-remove on error, timeout or cancellation; confirm termination; remove temporary snapshots/output under a bounded retention policy. Fail closed if cleanup cannot be confirmed. |

## Next steps

1. Diagnose Docker Desktop log access and WSL service permissions in a normal user session. Obtain approval before any installation, service repair, permission change, Windows feature change or firmware setting.
2. Once the daemon is reachable, use a benign pinned Linux image to verify non-root execution, disabled network, read-only mounts, resource caps, termination and cleanup. This is an infrastructure test, not generated-code execution.
3. Prepare reviewed Requests and Click Linux profiles and a digest-pinned offline image; implement and review the separate runner.
4. Seal independent P7 fixtures and historical snapshots before any held-out comparison.

**Current answer:** approved isolated behavioral execution is unavailable. Docker Desktop is the most plausible local backend, but its daemon, WSL access and virtualization readiness must be established before it can be approved.
