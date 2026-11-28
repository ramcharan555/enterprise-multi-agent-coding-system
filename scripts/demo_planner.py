"""Terminal demo for the existing CHANGE_REQUEST Planner workflow."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import runpy
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.llm.cloudflare import CloudflareChat, CloudflareError, redact_cloudflare_secrets
from app.llm.config import configured_model, load_local_environment

DEFAULT_REQUEST = (
    "Add rate limiting to the authentication endpoint while following the "
    "project's security requirements."
)


def _provider_configuration():
    model_name = configured_model()
    if not model_name or ":" not in model_name:
        return ["Set MODEL in provider:model format, for example openai:gpt-4.1-mini."]

    provider = model_name.split(":", 1)[0]
    if provider == "cloudflare":
        try:
            CloudflareChat.from_environment(model_name.split(":", 1)[1])
        except CloudflareError as exc:
            return [str(exc)]
        return []
    packages = {
        "openai": ("langchain_openai", "OPENAI_API_KEY"),
        "anthropic": ("langchain_anthropic", "ANTHROPIC_API_KEY"),
        "google_genai": ("langchain_google_genai", "GOOGLE_API_KEY"),
        "groq": ("langchain_groq", "GROQ_API_KEY"),
        "ollama": ("langchain_ollama", None),
    }
    missing = []
    if not importlib.util.find_spec("langchain"):
        missing.append("Install LangChain: python -m pip install langchain.")
    package, key_name = packages.get(provider, (None, None))
    if package is None:
        missing.append("Unsupported or unrecognized MODEL provider.")
    elif not importlib.util.find_spec(package):
        missing.append(f"Install the {provider} integration: python -m pip install {package.replace('_', '-')}.")
    if key_name and not os.environ.get(key_name):
        missing.append(f"Set the {key_name} environment variable.")
    return missing


def _configuration_gaps():
    gaps = []
    corpus = os.environ.get("KNOWLEDGE_CORPUS_DIR", "").strip()
    if not corpus:
        gaps.append(
            "Set KNOWLEDGE_CORPUS_DIR to a directory containing enterprise policy/requirements documents."
        )
    elif not Path(corpus).expanduser().is_dir():
        gaps.append(f"KNOWLEDGE_CORPUS_DIR is not an existing directory: {corpus}")
    gaps.extend(_provider_configuration())
    return gaps


def _run_mock(request):
    from app.agents.orchestrator import AgentOrchestrator
    from app.query.router import QueryRouter

    fixtures = runpy.run_path(str(ROOT / "tests" / "test_planner.py"))
    toolkit = type("FixtureToolkit", (), {
        "repository_search": fixtures["FakeSearch"](),
    })()
    orchestrator = AgentOrchestrator(
        QueryRouter(), toolkit=toolkit,
        knowledge_agent=fixtures["FakeKnowledge"](),
        planner_model=fixtures["PlanModel"](),
    )
    return orchestrator.run(request)


def _print_section(title):
    print(f"\n{'=' * 78}\n{title}\n{'=' * 78}")


def _print_report(request, output, simulated=False, configuration_gaps=None):
    result = output.get("result") or {}
    grounding = result.get("grounding") or {}
    constraints = grounding.get("constraints") or []
    code_evidence = grounding.get("code_evidence") or []
    plan = result.get("plan")

    if simulated:
        print("*** SIMULATED DEMO: fixture context, fixture enterprise rule, and mock model. ***")
    _print_section("1. Developer change request")
    print(request)
    print(f"Route selected: {output.get('intent', 'unknown')} (agent: {output.get('agent', 'unknown')})")

    _print_section("2. Agent 1 repository retrieval evidence")
    if code_evidence:
        for pointer in code_evidence:
            print(f"- {pointer}" + (" [SIMULATED]" if simulated else ""))
    else:
        print("No repository evidence returned.")

    _print_section("3. Agent 2 enterprise constraints and original sources")
    if constraints:
        for constraint in constraints:
            label = " [SIMULATED]" if simulated else ""
            print(f"- {constraint.get('id')}{label}: {constraint.get('rule')}")
            print(f"  Source: {constraint.get('source', 'not provided')}")
    else:
        print("No cited enterprise constraints returned.")

    _print_section("4. Generated structured change plan")
    if plan:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    else:
        print("No plan was generated.")
        if result.get("error"):
            print(f"Reason: {result['error']}")
        for gap in configuration_gaps or []:
            print(f"Configuration needed: {gap}")

    _print_section("5. Affected files and implementation steps")
    if plan:
        for item in plan.get("affected_files", []):
            print(f"- [{item['action']}] {item['path']}: {item['reason']}")
        for step in plan.get("steps", []):
            print(f"- {step['id']}: {step['description']} (files: {', '.join(step.get('files', []))})")
    else:
        print("Unavailable because no plan was generated.")

    _print_section("6. Acceptance criteria, tests, and risks")
    if plan:
        for step in plan.get("steps", []):
            print(f"- {step['id']} acceptance: {step['acceptance_criteria']}")
        print("Tests to run:")
        for item in plan.get("tests", {}).get("existing_to_run", []):
            print(f"  - Existing: {item}")
        for item in plan.get("tests", {}).get("new_to_add", []):
            print(f"  - Add: {item}")
        print("Risks:")
        for risk in plan.get("risks", []):
            print(f"  - {risk}")
    else:
        print("Unavailable because no plan was generated.")

    _print_section("7. Validator, repairs, and final status")
    errors = result.get("validation_errors") or []
    if errors:
        for error in errors:
            description = error.get("description", str(error)) if isinstance(error, dict) else str(error)
            print(f"- {description}")
    else:
        print("Validator errors: none reported.")
    print(f"Repair/generation attempts: {result.get('attempts', 0)} (maximum: 3 total)")
    print(f"Final validity: {'VALID' if result.get('valid') else 'INVALID / NOT GENERATED'}")
    metadata = result.get("model_metadata")
    if metadata:
        print(f"Model: {metadata['provider']}:{metadata['model']}")
        for number, call in enumerate(metadata["calls"], 1):
            print(f"Provider call {number} ({call.get('phase', 'generation')}): "
                  f"{call['latency_ms']} ms, usage {call['token_usage'] or 'unavailable'}")
    if result.get("limitations"):
        print("Validation limitations:")
        for limitation in result["limitations"]:
            print(f"- {limitation}")
    if "semantic_review_verdict" in result:
        _print_section("8. Semantic review and human approval")
        print(f"Semantic verdict: {result['semantic_review_verdict']}")
        print(f"Review calls: {result['review_calls']}")
        print(f"Human approval: {result['human_approval_status']}")
        print(f"Ready for P4: {result['ready_for_p4']}")
        for record in result["review_history"]:
            print(f"- Draft {record['generation_attempt']}: {record['verdict']}")
            if record["error"]:
                print(f"  {record['error']}")
            for issue in (record["review"] or {}).get("blocking_issues", []):
                print(f"  Blocking issue: {issue}")


def _safe_output(value):
    if isinstance(value, dict):
        return {_safe_output(key): _safe_output(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_safe_output(item) for item in value]
    return redact_cloudflare_secrets(value) if isinstance(value, str) else value


def _save_live_output(path, output):
    payload = _safe_output(output)
    result = payload["result"]
    saved_sources = {}
    for constraint in (result.get("grounding") or {}).get("constraints", []):
        original_source = constraint["source"]
        source = Path(original_source)
        if source.is_absolute():
            try:
                source = source.relative_to(ROOT)
            except ValueError:
                source = Path(source.name)
        constraint["source"] = source.as_posix()
        saved_sources[original_source] = constraint["source"]
    for record in [*result.get("review_history", []), result.get("semantic_review") or {}]:
        for assessment in (record.get("review") or {}).get("assessments", []):
            assessment["evidence"] = [saved_sources.get(ref, ref) for ref in assessment["evidence"]]
    payload["recorded_at_utc"] = datetime.now(timezone.utc).isoformat()
    payload["simulated"] = False
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", default=DEFAULT_REQUEST, help="Developer change request")
    parser.add_argument("--repository-hints", help="Optional source symbols to focus repository search in a real run")
    parser.add_argument("--output", type=Path, help="Save a strict live result as JSON to a new file")
    parser.add_argument("--review", action="store_true", help="Semantically review and revise under bounded budgets")
    parser.add_argument("--review-budget", type=int, choices=(1, 2, 3), help="Maximum review model calls")
    parser.add_argument("--baseline", type=Path, help="Start review with an existing live JSON artifact for this request")
    parser.add_argument("--review-feedback", type=Path, help="Read earlier human observations from a local text file")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mock", action="store_true", help="Always run the labeled fixture demonstration")
    mode.add_argument("--live", action="store_true", help="Require real configuration and disable mock fallback")
    args = parser.parse_args(argv)
    if args.output and not args.live:
        parser.error("--output requires --live")
    if args.review and not args.live:
        parser.error("--review requires --live")
    if (args.baseline or args.review_feedback or args.review_budget) and not args.review:
        parser.error("--baseline, --review-feedback and --review-budget require --review")
    if args.output and args.output.exists():
        print("Output file already exists. Choose a new path for this live run.")
        return 1
    if not args.mock:
        try:
            load_local_environment()
        except RuntimeError as exc:
            print(str(exc))
            return 1

    gaps = [] if args.mock else _configuration_gaps()
    if args.live and gaps:
        print("Real Planner configuration is incomplete:")
        for gap in gaps:
            print(f"- {gap}")
        return 1
    if args.mock or gaps:
        if gaps and not args.mock:
            print("Real Planner configuration is incomplete:")
            for gap in gaps:
                print(f"- {gap}")
            print("Running the clearly labeled simulated demonstration instead.\n")
        output = _run_mock(args.request)
        _print_report(args.request, output, simulated=True, configuration_gaps=gaps)
        return 0 if output.get("result", {}).get("valid") else 1

    from app.api import create_repository_qa_service

    run_options = {"repository_hints": args.repository_hints}
    if args.review:
        from app.agents.planner import ChangePlan

        try:
            baseline = None
            if args.baseline:
                saved = json.loads(args.baseline.read_text(encoding="utf-8"))
                if saved["simulated"] is not False or saved["query"] != args.request:
                    raise ValueError("Baselines must be live results for this exact request.")
                baseline = ChangePlan.model_validate(saved["result"]["plan"])
            prior_feedback = args.review_feedback.read_text(encoding="utf-8") if args.review_feedback else ""
        except (OSError, ValueError, TypeError, KeyError):
            print("Could not read the review inputs. Use a live ChangePlan artifact for the exact request and UTF-8 feedback.")
            return 1
        run_options.update(semantic_review=True, baseline_plan=baseline, prior_feedback=prior_feedback,
                           max_reviews=args.review_budget or 3)
    try:
        service = create_repository_qa_service()
        output = service.orchestrator.run(args.request, **run_options)
    except Exception as exc:
        print(redact_cloudflare_secrets(f"Real Planner initialization failed: {type(exc).__name__}: {exc}"))
        print("Use --mock for the fixture demonstration, or fix the setup listed above.")
        return 1
    _print_report(redact_cloudflare_secrets(args.request), _safe_output(output))
    result = output.get("result") or {}
    complete = result.get("eligible_for_human_approval") if args.review else result.get("valid")
    if args.output and (complete or (args.review and "semantic_review_verdict" in result)):
        try:
            _save_live_output(args.output, output)
        except OSError:
            print("Could not save the live result. Choose a writable path for a new output file.")
            return 1
        print("Saved the live result as JSON.")
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
