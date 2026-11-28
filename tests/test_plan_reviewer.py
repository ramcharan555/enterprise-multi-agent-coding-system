from copy import deepcopy

import pytest

from app.agents.plan_reviewer import PlanReview
from app.agents.planner import ChangePlan, run_planner
from app.llm.cloudflare import CloudflareError, StructuredOutputError
from test_planner import context, make_plan


RULES = [{"id": "C1", "rule": "Never expose a blocked operation for later dispatch.", "source": "policy.md"}]


class QueueModel:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []

    def with_structured_output(self, schema):
        def invoke(prompt):
            self.calls.append((schema, prompt))
            reply = next(self.replies)
            if isinstance(reply, Exception):
                raise reply
            return reply

        return type("Generator", (), {"invoke": staticmethod(invoke)})()


def assessment(verdict="pass", constraint_verdict="met", **overrides):
    return {"verdict": verdict, "assessments": [{"constraint_id": "C1", "verdict": constraint_verdict,
             "assessment": "Compared the plan with the policy.", "step_ids": ["S1"],
             "evidence": ["app/auth.py:L2-4", "policy.md"]}],
            "contradictions": [], "missing_requirements": [], "revision_feedback": [],
            "blocking_issues": [], "unresolved_questions": [], **overrides}


def run(model, **kwargs):
    return run_planner("Original developer request", code_context=context(), constraints=RULES,
                       model=model, semantic_review=True, **kwargs)


def test_baseline_is_reviewed_then_revised_with_original_evidence():
    baseline = make_plan(task_summary="Expose the blocked action to the caller for later dispatch")
    updated = make_plan(task_summary="Withhold the blocked action and verify zero dispatches")
    findings = assessment("revise", "unmet", contradictions=["Expose versus block"],
                          missing_requirements=["An observable transport assertion"],
                          revision_feedback=["Return no sendable action and assert zero dispatches"])
    model = QueueModel(findings, updated, assessment())

    result = run(model, baseline_plan=baseline)

    assert result["structural_valid"] and result["semantic_review_verdict"] == "pass"
    assert result["attempts"] == 1 and result["review_calls"] == 2
    assert result["generation_history"][0]["plan"] == baseline.model_dump()
    assert result["generation_history"][0]["origin"] == "baseline"
    assert result["review_history"][0]["review"] == findings
    assert result["plan"] == updated.model_dump()
    assert result["human_approval_status"] == "pending" and not result["ready_for_p4"]
    assert result["eligible_for_human_approval"]
    assert result["grounding"] == {"code_evidence": ["app/auth.py:L2-4"], "constraints": RULES}
    assert [schema for schema, _ in model.calls] == [PlanReview, ChangePlan, PlanReview]
    for _, prompt in model.calls:
        assert "Original developer request" in prompt and "policy.md" in prompt and "app/auth.py:L2-4" in prompt
    assert baseline.task_summary in model.calls[1][1] and findings["revision_feedback"][0] in model.calls[1][1]


def test_human_rejection_requires_revised_baseline_before_model_review():
    baseline = make_plan(task_summary="Expose a blocked action for later dispatch")
    updated = make_plan(task_summary="Return the original response without a sendable action")
    feedback = "Do not return a sendable blocked action. Assert zero dispatches."
    model = QueueModel(baseline, updated, assessment())

    result = run(model, baseline_plan=baseline, prior_feedback=feedback)

    assert [schema for schema, _ in model.calls] == [ChangePlan, ChangePlan, PlanReview]
    assert all(feedback in prompt for _, prompt in model.calls)
    assert result["generation_history"][0]["review_skipped"]
    assert result["generation_history"][1]["review_skipped"]
    assert result["attempts"] == 2 and result["review_calls"] == 1
    assert result["eligible_for_human_approval"] and not result["ready_for_p4"]


def test_copying_human_rejected_baseline_cannot_produce_pass():
    baseline = make_plan()
    result = run(QueueModel(baseline), baseline_plan=baseline, prior_feedback="Known blocker", max_repairs=0)
    assert result["valid"] and result["semantic_review_verdict"] == "revise"
    assert result["review_calls"] == 0 and not result["eligible_for_human_approval"]


@pytest.mark.parametrize("findings", [
    assessment("pass", "unmet", missing_requirements=["Required behavior missing"], revision_feedback=["Address it"]),
    assessment(contradictions=["Two steps prescribe incompatible behaviors"], revision_feedback=["Reconcile steps"]),
])
def test_structural_pass_with_semantic_blockers_is_not_ready(findings):
    result = run(QueueModel(make_plan(), findings), max_repairs=0)
    assert result["valid"] and result["structural_valid"]
    assert result["semantic_review_verdict"] == "revise"
    assert not result["eligible_for_human_approval"] and not result["ready_for_p4"]


@pytest.mark.parametrize("reply,error", [
    (assessment("uncertain", "uncertain", unresolved_questions=["Unknown runtime behavior"]), None),
    ({"verdict": "pass"}, "valid structured result"),
    (StructuredOutputError("invalid JSON"), "valid structured result"),
    (assessment(assessments=[]), "exactly once"),
    (CloudflareError("Workers AI rate limit (HTTP 429)."), "HTTP 429"),
])
def test_uncertainty_and_reviewer_errors_stop_safely(reply, error):
    result = run(QueueModel(make_plan(), reply))
    assert result["structural_valid"] and result["semantic_review_verdict"] == "uncertain"
    assert result["review_calls"] == result["attempts"] == 1
    assert result["human_approval_status"] == "pending" and not result["ready_for_p4"]
    assert not result["eligible_for_human_approval"]
    if error:
        assert error in result["semantic_review"]["error"]


def test_reviewer_rejects_invented_step_and_source():
    findings = deepcopy(assessment())
    findings["assessments"][0].update(step_ids=["S99"], evidence=["fake.md"])
    result = run(QueueModel(make_plan(), findings))
    assert result["semantic_review_verdict"] == "uncertain"
    assert "outside the supplied evidence" in result["semantic_review"]["error"]


def test_independent_call_budgets_and_invalid_drafts_skip_review():
    invalid = make_plan(affected_files=[])
    revise = assessment("revise", "unmet", revision_feedback=["Fix behavior"])
    model = QueueModel(invalid, make_plan(), revise, make_plan(), revise)
    result = run(model, max_repairs=99, max_reviews=99)
    assert result["attempts"] == 3 and result["review_calls"] == 2 and result["review_budget"] == 3
    assert [schema for schema, _ in model.calls] == [ChangePlan, ChangePlan, PlanReview, ChangePlan, PlanReview]
    assert not result["generation_history"][0]["structural_validation"]["valid"]
    assert result["semantic_review_verdict"] == "revise" and not result["ready_for_p4"]


def test_baseline_can_exhaust_review_budget_without_generation():
    model = QueueModel(assessment("revise", "unmet", revision_feedback=["Fix behavior"]))
    result = run(model, baseline_plan=make_plan(), max_reviews=1)
    assert result["attempts"] == 0 and result["review_calls"] == 1
    assert result["structural_valid"] and not result["ready_for_p4"]


def test_missing_policy_prevents_generation_and_review():
    model = QueueModel()
    result = run_planner("change", code_context=context(), constraints=[], model=model, semantic_review=True)
    assert not model.calls and result["attempts"] == result["review_calls"] == 0
    assert not result["structural_valid"] and not result["ready_for_p4"]
