"""Grounded, deterministic validation and bounded generation for change plans."""

from __future__ import annotations

import re
import json
from collections import defaultdict, deque
from pathlib import PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError as SchemaValidationError

from app.agents.plan_reviewer import ReviewOutputError, review_plan
from app.llm.cloudflare import CloudflareChat, CloudflareError, StructuredOutputError
from app.llm.config import create_chat_model


class AffectedFile(BaseModel):
    path: str
    action: Literal["modify", "create"]
    symbols: list[str] = Field(default_factory=list)
    reason: str
    evidence: list[str] = Field(default_factory=list)


class PlanStep(BaseModel):
    id: str
    description: str
    files: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    constraint_ids: list[str] = Field(default_factory=list)
    acceptance_criteria: str


class TestPlan(BaseModel):
    __test__ = False
    existing_to_run: list[str] = Field(default_factory=list)
    new_to_add: list[str] = Field(default_factory=list)


class ChangePlan(BaseModel):
    task_summary: str
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    affected_files: list[AffectedFile]
    steps: list[PlanStep] = Field(min_length=1, max_length=10)
    tests: TestPlan
    risks: list[str] = Field(default_factory=list)


class ValidationError(BaseModel):
    category: str
    affected: str | None = None
    description: str
    suggested_correction: str | None = None


class PlanValidation(BaseModel):
    valid: bool
    errors: list[ValidationError]
    limitations: list[str] = Field(default_factory=list)


def validate_plan(
    plan: ChangePlan,
    code_context: dict[str, Any],
    constraints: list[dict[str, str]],
) -> PlanValidation:
    errors: list[ValidationError] = []
    limitations: list[str] = []
    known_files = set(code_context.get("files", []))
    symbol_files = code_context.get("symbol_files", {})
    known_symbols = set(code_context.get("symbols", []))
    file_lines = code_context.get("file_lines", {})
    evidence_refs = code_context.get("evidence", [])
    canonical_paths = set(known_files)

    def err(category, affected, description, suggestion=None):
        errors.append(ValidationError(category=category, affected=affected,
                                       description=description, suggested_correction=suggestion))

    if not plan.task_summary.strip():
        err("task_summary", None, "An implementation plan needs a nonblank task summary.")
    if not plan.affected_files:
        err("grounding", None, "An implementation plan needs an affected-file scope.")
    declared = {}
    for item in plan.affected_files:
        path = item.path.replace("\\", "/")
        if path != item.path or PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts:
            err("grounding", item.path, "Path is not a canonical repository-relative path.", "Use the canonical path from Agent 1.")
        if path in declared:
            err("grounding", path, "Affected file is declared more than once.")
        declared[path] = item
        if item.action == "modify" and path not in known_files:
            err("grounding", path, "Modified file is absent from the repository graph.", "Use an existing graph path or mark a genuinely new file create.")
        if item.action == "create" and path in known_files:
            err("grounding", path, "File marked create already exists in the repository graph.", "Mark it modify.")
        for symbol in item.symbols:
            if symbol not in known_symbols:
                err("grounding", path, f"Existing symbol '{symbol}' is absent from the repository graph.")
            elif symbol_files.get(symbol) and path not in symbol_files[symbol]:
                err("grounding", path, f"Symbol '{symbol}' is not associated with this file.")
        if not item.evidence:
            err("evidence", path, "Affected file has no evidence references.")
        for pointer in item.evidence:
            match = re.match(r"^(.+?):L(\d+)(?:-(\d+))?$", pointer)
            if not match:
                if item.action == "create" and pointer.startswith("request:"):
                    continue
                err("evidence", path, f"Evidence pointer '{pointer}' is malformed or unsupported.")
                continue
            refpath = match.group(1).replace("\\", "/")
            lo, hi = int(match.group(2)), int(match.group(3) or match.group(2))
            if refpath not in canonical_paths:
                err("evidence", path, f"Evidence references unknown repository file '{refpath}'.")
            elif item.action == "modify" and refpath != path:
                err("evidence", path, f"Evidence '{pointer}' does not support this affected file.")
            elif refpath in file_lines and (lo < 1 or hi < lo or hi > file_lines[refpath]):
                err("evidence", path, f"Evidence line range '{pointer}' is outside available source lines.")
            elif evidence_refs and pointer not in evidence_refs:
                err("evidence", path, f"Evidence '{pointer}' was not returned by Agent 1.")
            elif not evidence_refs:
                limitations.append("Exact evidence pointers could not be checked against retrieval metadata.")

    ids = [step.id for step in plan.steps]
    idset = set(ids)
    if len(ids) != len(idset):
        err("steps", None, "Step IDs must be unique.")
    graph: dict[str, list[str]] = defaultdict(list)
    indegree = {key: 0 for key in idset}
    for step in plan.steps:
        if not step.id.strip() or not step.description.strip() or not step.files:
            err("steps", step.id, "An executable step needs an ID, description and affected file.")
        for dep in step.depends_on:
            if dep not in idset:
                err("steps", step.id, f"Dependency '{dep}' does not identify a plan step.")
            elif dep in indegree:
                graph[dep].append(step.id)
                indegree[step.id] += 1
        for path in step.files:
            if path not in declared:
                err("steps", step.id, f"Step references undeclared file '{path}'.")
        if not step.acceptance_criteria.strip():
            err("steps", step.id, "Step has no meaningful acceptance criteria.")
    queue = deque(key for key, degree in indegree.items() if degree == 0)
    seen = 0
    while queue:
        current = queue.popleft()
        seen += 1
        for child in graph[current]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    if seen != len(indegree):
        err("steps", None, "Step dependencies contain a cycle.")
    if set(declared) - {path for step in plan.steps for path in step.files}:
        err("steps", None, "Every affected file must be assigned to an implementation step.")

    required = {item["id"] for item in constraints}
    covered = {cid for step in plan.steps for cid in step.constraint_ids}
    for cid in covered - required:
        err("constraints", cid, "Step references a constraint absent from this planning run.")
    for cid in required - covered:
        err("constraints", cid, "Retrieved enterprise constraint is not addressed by any step.")
    return PlanValidation(valid=not errors, errors=errors, limitations=list(dict.fromkeys(limitations)))


def get_code_context(request: str, toolkit=None, *, repository_hints: str | None = None) -> dict[str, Any]:
    """Use the configured Agent 1 tools; unavailable tools are an explicit error."""
    if toolkit is None:
        raise RuntimeError("Agent 1 repository toolkit is not configured")
    search_tool = getattr(toolkit, "repository_search", None)
    if search_tool is None:
        raise RuntimeError("Agent 1 repository search interface is unavailable")
    search_query = f"{request} {repository_hints}" if repository_hints else request
    results = search_tool.run(search_query, top_k=12)
    chunks = getattr(search_tool.retriever, "chunks", {})
    graph_nodes = getattr(search_tool.retriever, "graph_nodes", {})
    if not graph_nodes:
        graph_path = getattr(search_tool.retriever, "graph_path", "data/graph.json")
        try:
            with open(graph_path, encoding="utf-8") as graph_file:
                graph_nodes = {node["id"]: node for node in json.load(graph_file)["nodes"]}
        except (OSError, ValueError, KeyError):
            graph_nodes = {}
    files = {node["file_path"].replace("\\", "/") for node in graph_nodes.values() if node.get("file_path")}
    symbol_files: dict[str, set[str]] = defaultdict(set)
    for node in graph_nodes.values():
        name, path = node.get("name"), node.get("file_path")
        if name and path:
            symbol_files[name].add(path.replace("\\", "/"))
    evidence = []
    summaries = []
    for result in results:
        path = result["file_path"].replace("\\", "/")
        start, end = result["start_line"], result["end_line"]
        pointer = f"{path}:L{start}-{end}"
        evidence.append(pointer)
        lines = result.get("source", "").splitlines()
        if len(lines) > 180:
            lines = [*lines[:15], "[Middle of oversized source excerpt omitted.]", *lines[-165:]]
        excerpt = "\n".join(lines)
        summaries.append(f"{pointer} {result.get('name', '')}: {excerpt}")
    if not results:
        raise RuntimeError("Agent 1 returned no repository evidence for this request")
    return {"summary": "\n".join(summaries), "files": files,
            "citation_records": dict(zip(evidence, results)),
            "retrieved_symbols": sorted({result["name"] for result in results if result.get("name")}),
            "symbols": set(symbol_files), "symbol_files": symbol_files,
            "evidence": evidence,
            "file_lines": {path: max((c["end_line"] for c in chunks.values() if c["file_path"].replace("\\", "/") == path), default=0) for path in files}}


def get_knowledge_context(request: str, agent=None) -> list[dict[str, str]]:
    """Adapt Agent 2 evidence while preserving its actual content and sources."""
    if agent is None:
        raise RuntimeError("Agent 2 knowledge agent is not configured; no enterprise rules were fabricated")
    if hasattr(agent, "retrieve_policy"):
        return agent.retrieve_policy(request)
    result = agent.ask(request)
    evidence = getattr(result, "evidence", None)
    if evidence is None and isinstance(result, dict):
        evidence = result.get("evidence")
    constraints = []
    for i, item in enumerate(evidence or [], 1):
        get = item.get if isinstance(item, dict) else lambda key, default=None: getattr(item, key, default)
        content = get("content", "")
        source = get("source", "")
        if content and source:
            constraints.append({"id": f"C{i}", "rule": content, "source": source})
    if not constraints:
        raise RuntimeError("Agent 2 returned no cited enterprise evidence for this request")
    return constraints


def run_planner(request: str, *, code_context=None, constraints=None, model=None,
                max_repairs: int = 2, semantic_review: bool = False,
                max_reviews: int = 3, baseline_plan: ChangePlan | None = None,
                prior_feedback: str = "", progress=None) -> dict[str, Any]:
    """Generate, validate and optionally review a plan under separate call budgets."""
    generation_budget = 1 + max(0, min(max_repairs, 2))
    review_budget = max(0, min(max_reviews, 3))
    attempts = 0
    plan = baseline_plan if semantic_review else None
    previous_draft = plan
    errors = []
    limitations = []
    error = None
    code = None
    rules = None
    first_call = 0
    generation_history = []
    review_history = []
    call_labels = []
    review_feedback = None

    def label_call(phase, count):
        if isinstance(model, CloudflareChat):
            call_labels.extend({"phase": phase, "attempt": count} for _ in model.calls[first_call + len(call_labels):])

    def assess(draft):
        nonlocal errors, limitations, review_feedback
        checked = validate_plan(draft, code, rules)
        errors, limitations = checked.errors, checked.limitations
        if not semantic_review:
            return checked.valid
        generation_history.append({"attempt": attempts, "origin": "generated" if attempts else "baseline",
                                   "plan": draft.model_dump(), "structural_validation": checked.model_dump()})
        if not checked.valid:
            return False
        if prior_feedback.strip() and baseline_plan is not None and draft == baseline_plan:
            # Human findings against this baseline cannot be cleared by a model vote.
            generation_history[-1]["review_skipped"] = "Requires revision due to prior human findings."
            return False
        if len(review_history) >= review_budget:
            return True
        record = {"generation_attempt": attempts, "verdict": "uncertain", "review": None, "error": None}
        review_history.append(record)
        if progress:
            progress('reviewing', f'Semantic review {len(review_history)} started after structural validation.')
        try:
            review = review_plan(model, request, code, rules, draft, checked, prior_feedback)
        except (StructuredOutputError, SchemaValidationError):
            record["error"] = "The semantic reviewer did not return a valid structured result."
        except (CloudflareError, ReviewOutputError) as exc:
            record["error"] = str(exc)
        except Exception as exc:
            record["error"] = f"Semantic review failed: {type(exc).__name__}."
        else:
            record.update(verdict=review.verdict, review=review.model_dump())
            if review.verdict == "revise":
                review_feedback = record["review"]
        finally:
            label_call("review", len(review_history))
        if progress:
            progress('reviewing', f'Semantic review returned {record["verdict"]}.')
        return record["verdict"] != "revise" or len(review_history) >= review_budget

    try:
        code = code_context if code_context is not None else get_code_context(request)
        rules = constraints if constraints is not None else get_knowledge_context(request)
        if semantic_review and not rules:
            raise ReviewOutputError("Semantic review requires original sourced enterprise constraints.")
        if model is None:
            model = create_chat_model()
        if isinstance(model, CloudflareChat):
            first_call = len(model.calls)
        finished = plan is not None and assess(plan)
        generator = None
        while not finished and attempts < generation_budget:
            if semantic_review and len(review_history) >= review_budget:
                break
            if generator is None:
                generator = model.with_structured_output(ChangePlan)
            attempts += 1
            if progress:
                progress('planning', f'Plan generation attempt {attempts} started.')
            previous_plan = previous_draft.model_dump_json() if previous_draft is not None else "None"
            prompt = (f"Plan this developer change without writing code.\nRequest: {request}\n"
                      "For each existing file to modify, copy a pointer for that same file verbatim "
                      "from the exact pointer list into evidence. Never append the symbol name to a pointer. "
                      "Only mark a genuinely new path as create. The symbols field names existing symbols only. "
                      "Avoid proposing edits to existing files without retrieved evidence; reuse existing APIs where suitable. "
                      "Declare every file that a step will edit, including test files, exactly once in affected_files. "
                      "Merge declarations for the same path, keeping their evidence and existing symbols. "
                      "Link steps to applicable constraint IDs and record dependencies and measurable acceptance criteria. "
                      "Address required execution modes separately and preserve behavior explicitly protected by policy. "
                      "For a prohibited action, specify a deterministic test that observes it was never attempted, "
                      "and update only old test expectations that conflict with the policy. Preserve independent helper "
                      "contracts and their direct tests. Name explicit regression tests to run.\n"
                      f"Exact evidence pointers: {code.get('evidence', [])}\n"
                      f"Repository excerpts: {code['summary']}\nIndexed paths: {sorted(code['files'])}\n"
                      f"Retrieved symbols: {code.get('retrieved_symbols', sorted(code['symbols']))}\nConstraints: {rules}\n"
                      f"Previous draft to revise: {previous_plan}\n"
                      f"Previous validation errors to repair: {[e.model_dump() for e in errors]}\n"
                      f"Earlier human observations: {prior_feedback or 'None'}\n"
                      f"Semantic review feedback to resolve: {json.dumps(review_feedback, ensure_ascii=False)}")
            plan = None
            limitations = []
            try:
                candidate = generator.invoke(prompt)
                plan = candidate if isinstance(candidate, ChangePlan) else ChangePlan.model_validate(candidate)
            except (StructuredOutputError, SchemaValidationError) as exc:
                description = str(exc) if isinstance(exc, StructuredOutputError) else (
                    f"Output did not match ChangePlan ({exc.error_count()} schema errors). "
                    "Use the required fields and types from the supplied schema."
                )
                errors = [ValidationError(category="structured_output", description=description)]
                if semantic_review:
                    generation_history.append({"attempt": attempts, "origin": "generated", "plan": None,
                                               "structural_validation": PlanValidation(valid=False, errors=errors).model_dump()})
                continue
            finally:
                label_call("generation", attempts)
            previous_draft = plan
            finished = assess(plan)
    except Exception as exc:
        error = f"Planner failed: {exc}" if isinstance(exc, (CloudflareError, ReviewOutputError)) else (
            f"Planner failed: {type(exc).__name__}. Check model configuration and provider availability."
        )

    result = {"plan": plan.model_dump() if plan is not None else None,
              "valid": plan is not None and not errors and error is None,
              "validation_errors": [e.model_dump() for e in errors],
              "limitations": limitations, "attempts": attempts, "error": error,
              "grounding": ({"code_evidence": code.get("evidence", []), "constraints": rules}
                            if code is not None and rules is not None else None)}
    if isinstance(model, CloudflareChat):
        result["model_metadata"] = {"provider": "cloudflare", "model": model.model,
                                    "calls": [{**call, **label} for call, label in
                                              zip(model.calls[first_call:], call_labels)]}
    if semantic_review:
        final_review = review_history[-1] if review_history and review_history[-1]["generation_attempt"] == attempts else None
        blocked_by_human = baseline_plan is not None and plan == baseline_plan and bool(prior_feedback.strip())
        verdict = final_review["verdict"] if final_review else ("revise" if blocked_by_human else "uncertain")
        result.update(structural_valid=result["valid"], semantic_review_verdict=verdict,
                      semantic_review=final_review, generation_history=generation_history,
                      review_history=review_history, review_calls=len(review_history),
                      review_budget=review_budget, human_approval_status="pending", ready_for_p4=False,
                      eligible_for_human_approval=result["valid"] and verdict == "pass",
                      prior_review_feedback=prior_feedback)
    return result
