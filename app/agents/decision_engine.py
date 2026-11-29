"""Deterministic, conservative assessment for adaptive coding handoffs."""

import re
from typing import Literal

from pydantic import BaseModel, Field

from app.query.router import explicit_planning_requested

Level = Literal['low', 'medium', 'high', 'unknown']


class TaskAssessment(BaseModel):
    """Scoped input from an interactive client or recorded assessment, not model confidence."""

    source: str = ''
    scope: str = ''
    target_files: list[str] = Field(default_factory=list)
    create_files: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    required_checks: list[str] = Field(default_factory=list)
    kind: Literal['editorial', 'localized_behavior', 'feature', 'unknown'] = 'unknown'
    test_scope: Literal['targeted', 'integration', 'unknown'] = 'unknown'
    dependencies: Literal['local', 'cross_file', 'unknown'] = 'unknown'
    architecture_change: bool = False
    public_interface_change: bool = False
    ambiguous_requirements: list[str] = Field(default_factory=list)
    unresolved_assumptions: list[str] = Field(default_factory=list)
    risk: Level = 'unknown'
    risk_factors: list[Literal['auth', 'security', 'sensitive_data', 'migration', 'destructive']] = Field(default_factory=list)
    policy_status: Literal['applicable', 'verified_not_applicable', 'unknown'] = 'unknown'
    policy_source: str = ''
    policy_markers: list[str] = Field(default_factory=list)
    policy_scope_reason: str = ''
    policy_conflicts: list[str] = Field(default_factory=list)
    planning_requested: bool = False
    review_requested: bool = False


class DecisionPolicy(BaseModel):
    max_fast_files: int = Field(default=1, ge=1, le=3)
    retrieval_attempts: int = Field(default=2, ge=1, le=3)
    planner_attempts: int = Field(default=3, ge=1, le=3)
    review_calls: int = Field(default=2, ge=1, le=3)
    review_low_risk_plans: bool = False
    allow_medium_risk_handoff: bool = True


class Blocker(BaseModel):
    code: str
    detail: str
    source: str | None = None


class AdaptiveDecision(BaseModel):
    task_complexity: Level
    risk_level: Level
    execution_path: Literal['fast', 'planned', 'human_assisted']
    planner_required: bool
    semantic_review_required: bool
    human_intervention_required: bool
    autonomous_execution_allowed: bool = False
    decision_reasons: list[str]
    evidence_sufficient: bool
    missing_evidence: list[str]
    blocking_issues: list[Blocker]
    recommended_next_action: str
    workflow_status: Literal['assessed', 'handoff_ready', 'blocked']


def decide(request, task: TaskAssessment, policy: DecisionPolicy, *, missing_evidence=(), known_blockers=(), authorized=False):
    blockers = list(known_blockers)
    reasons = []
    missing = list(missing_evidence)
    explicit = task.planning_requested or task.review_requested or explicit_planning_requested(request)
    risk = task.risk if task.source.strip() else 'unknown'
    danger = re.search(
        r'\b(?:change|modify|remove|disable|bypass|drop|delete|migrate|alter)\b[^.\n]{0,90}'
        r'\b(?:authentication|authorization|access control|security policy|production data|credentials|database schema)\b',
        request, re.I,
    )
    if task.risk_factors or danger:
        risk = 'high'
        reasons.append('Declared or textual safety signals require conservative handling.')
    elif task.public_interface_change and risk == 'low':
        risk = 'medium'
        reasons.append('A public interface change raises the risk classification.')

    if task.architecture_change:
        complexity = 'high'
        reasons.append('The task changes architecture.')
    elif task.dependencies == 'cross_file' or task.public_interface_change or task.test_scope == 'integration' or task.kind == 'feature' or task.create_files:
        complexity = 'medium'
        reasons.append('The scope, dependency, interface or testing assessment calls for planning.')
    elif (task.source.strip() and task.kind in ('editorial', 'localized_behavior')
          and task.dependencies == 'local' and task.test_scope == 'targeted' and task.target_files):
        complexity = 'low' if len(set(task.target_files)) <= policy.max_fast_files else 'medium'
        reasons.append('The scoped assessment identifies local dependencies and targeted validation.')
    else:
        complexity = 'unknown'
        reasons.append('Complexity could not be established from the scoped assessment.')

    if missing:
        blockers.extend(Blocker(code='missing_evidence', detail=item) for item in missing)
    blockers.extend(Blocker(code='requirements', detail=item, source=task.source or None)
                    for item in [*task.ambiguous_requirements, *task.unresolved_assumptions])
    blockers.extend(Blocker(code='policy_conflict', detail=item, source=task.policy_source or None)
                    for item in task.policy_conflicts)
    if risk == 'high' or (risk == 'medium' and not policy.allow_medium_risk_handoff):
        if authorized:
            reasons.append('A recorded human decision authorizes planning for this unchanged scope.')
        else:
            blockers.append(Blocker(code='authorization_required', detail='This risk level requires explicit human authorization.'))
    elif risk == 'unknown':
        blockers.append(Blocker(code='risk_unknown', detail='Supply a grounded risk assessment before handoff.'))
    if not all((task.source.strip(), task.scope.strip(), task.target_files,
                any(x.strip() for x in task.acceptance_criteria), any(x.strip() for x in task.required_checks))):
        blockers.append(Blocker(code='scope_incomplete', detail='Supply assessed scope, target files, acceptance criteria and checks.'))
    if blockers:
        path = 'human_assisted'
        reasons.extend(b.detail for b in blockers)
    elif complexity == risk == 'low' and not explicit:
        path = 'fast'
        reasons.append('The bounded scope, applicable policy evidence and targeted checks support a lightweight specification.')
    else:
        path = 'planned'
        if explicit:
            reasons.append('The developer explicitly requested a plan.')
        else:
            reasons.append('The assessed complexity or risk exceeds the fast-path envelope.')
    return AdaptiveDecision(
        task_complexity=complexity, risk_level=risk, execution_path=path, planner_required=path == 'planned',
        semantic_review_required=path == 'planned' and (task.review_requested or policy.review_low_risk_plans or complexity != 'low' or risk != 'low'),
        human_intervention_required=bool(blockers), evidence_sufficient=not missing and not task.policy_conflicts,
        decision_reasons=reasons, missing_evidence=missing, blocking_issues=blockers,
        recommended_next_action={'human_assisted': 'resolve_blockers', 'fast': 'prepare_specification', 'planned': 'generate_plan'}[path],
        workflow_status='blocked' if blockers else 'assessed',
    )
