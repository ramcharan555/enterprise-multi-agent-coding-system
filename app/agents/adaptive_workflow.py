"""Read-only P3.5 orchestration. Coding and testing are downstream contracts."""

import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from app.agents.decision_engine import Blocker, DecisionPolicy, TaskAssessment, decide
from app.agents.workspace import WorkspaceError, safe_new_file
from app.agents.planner import ChangePlan, get_code_context, get_knowledge_context, run_planner, validate_plan


class ChangeSpecification(BaseModel):
    developer_request: str
    intended_scope: str
    allowed_target_files: list[str]
    repository_evidence: list[str]
    enterprise_constraints: list[dict[str, str]]
    acceptance_criteria: list[str]
    required_checks: list[str]
    risk_level: Literal['low'] = 'low'
    repository_snapshot: dict


class HumanResolution(BaseModel):
    source: str = Field(min_length=1)
    notes: str = Field(min_length=1)
    action: Literal['clarify', 'supply_evidence', 'resolve_policy', 'correct_plan', 'retry', 'authorize', 'cancel']
    resolved_details: list[str] = Field(default_factory=list)


ESCALATION_ACTIONS = {
    'missing_evidence': ['supply_evidence', 'retry', 'cancel'],
    'policy_conflict': ['resolve_policy', 'cancel'],
    'requirements': ['clarify', 'cancel'],
    'authorization_required': ['authorize', 'cancel'],
    'known_policy_violation': ['correct_plan', 'resolve_policy', 'cancel'],
    'semantic_review': ['correct_plan', 'supply_evidence', 'retry', 'cancel'],
    'structural_validation': ['correct_plan', 'retry', 'cancel'],
    'scope_violation': ['clarify', 'correct_plan', 'cancel'],
}


def _verify_scope(root, task, code):
    hashes, pointers, issues = {}, [], []
    for path in dict.fromkeys(task.target_files):
        relative = PurePosixPath(path)
        if relative.is_absolute() or '..' in relative.parts or '\\' in path or ':' in path or relative.as_posix() != path:
            issues.append(f'No safe source file for assessed target {path}.')
            continue
        try:
            file = (root / path).resolve()
            if not file.is_relative_to(root) or not file.is_file():
                issues.append(f'No safe source file for assessed target {path}.')
                continue
            raw = file.read_bytes()
            lines = raw.decode('utf-8').splitlines()
        except (OSError, UnicodeError):
            issues.append(f'Could not verify the contents of {path}.')
            continue
        matches = []
        for pointer, record in code.get('citation_records', {}).items():
            if record.get('file_path', '').replace('\\', '/') != path:
                continue
            start, end = record['start_line'], record['end_line']
            excerpt = '\n'.join(lines[start - 1:end]).strip()
            if (pointer == f'{path}:L{start}-{end}' and 0 < start <= end <= len(lines)
                    and excerpt and excerpt == '\n'.join(record.get('source', '').splitlines()).strip()):
                matches.append(pointer)
        if not matches:
            issues.append(f'No retrieved excerpt matches the current source for {path}.')
            continue
        pointers.extend(matches)
        hashes[path] = hashlib.sha256(raw).hexdigest()
    for path in task.create_files:
        try:
            safe_new_file(root, path)
        except (WorkspaceError, OSError):
            issues.append(f'No safe create destination for assessed target {path}.')
    snapshot = {'repository_root': root.as_posix(), 'scope_file_sha256': hashes,
                'create_files': list(task.create_files),
                'snapshot_id': hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()}
    return snapshot, pointers, issues


def _scope_policy(task, retrieved):
    if (task.policy_status == 'unknown' or not task.policy_scope_reason.strip()
            or not task.policy_source.strip() or not task.policy_markers
            or any(not marker.strip() for marker in task.policy_markers)):
        return [], ['Policy applicability is unverified. Supply a sourced, scoped policy assessment.']
    source = Path(task.policy_source).resolve()
    matched = [p for p in retrieved if Path(p['source']).resolve() == source
               and any(marker in p['rule'] for marker in task.policy_markers)]
    if not all(any(marker in p['rule'] for p in matched) for marker in task.policy_markers):
        return [], ['The required policy excerpts were not retrieved from the assessed source.']
    if any(len({p['rule'] for p in matched if marker in p['rule']}) > 1 for marker in task.policy_markers):
        return [], ['Multiple different excerpts match the same policy marker; clarify which is authoritative.']
    if task.policy_status == 'verified_not_applicable' and not any(
        re.search(r'\b(exempt|not applicable|out of scope|does not apply)\b', p['rule'], re.I) for p in matched
    ):
        return [], ['A claim of non-applicability requires an explicit exemption or scope exclusion in the retrieved source.']
    return matched, []


class AdaptiveWorkflow:
    def __init__(self, toolkit, knowledge_agent, model=None, *, repository_root='repositories/requests',
                 policy=None, code_lookup=get_code_context, policy_lookup=get_knowledge_context, planner=run_planner):
        self.toolkit = toolkit
        self.knowledge_agent = knowledge_agent
        self.model = model
        self.root = Path(repository_root).resolve()
        self.policy = policy or DecisionPolicy()
        self.code_lookup = code_lookup
        self.policy_lookup = policy_lookup
        self.planner = planner

    def run(self, request, task: TaskAssessment, *, hints='', known_blockers=(), previous_outputs=None,
            resolution_history=(), _authorization_binding=None, progress=None):
        attempts = []
        planner_result = None
        handoff = None
        for number in range(1, self.policy.retrieval_attempts + 1):
            if progress:
                progress('retrieving', f'Repository and policy retrieval attempt {number} started.')
            focus = hints if number == 1 else ' '.join(filter(None, (hints, *task.target_files, *task.policy_markers)))
            try:
                code = self.code_lookup(request, self.toolkit, repository_hints=focus)
            except (RuntimeError, ValueError, OSError):
                code = {}
            try:
                retrieved = self.policy_lookup(f'{request}\nEvidence focus: {focus}' if focus else request,
                                               self.knowledge_agent)
            except (RuntimeError, ValueError, OSError):
                retrieved = []
            snapshot, pointers, missing = _verify_scope(self.root, task, code)
            missing.extend(f'Create path {path} was not explicitly requested.'
                           for path in task.create_files if path not in request)
            scoped_policy, policy_issues = _scope_policy(task, retrieved)
            if not pointers and not missing:
                missing.append('No assessed repository target has verified evidence.')
            missing.extend(policy_issues)
            attempts.append({'stage': 'retrieval', 'attempt': number, 'missing_evidence': list(missing),
                             'repository_pointers': list(pointers), 'retrieved_policy_ids': [p['id'] for p in retrieved]})
            if not missing or known_blockers or task.policy_conflicts or not focus and not task.target_files:
                break
        if progress:
            progress('assessing', f'Retrieval returned {len(code.get("evidence", []))} repository pointers and {len(retrieved)} policy excerpts. Adaptive assessment started.')
        binding = hashlib.sha256(json.dumps({'request': request, 'assessment': task.model_dump(),
                                            'snapshot': snapshot, 'policy': scoped_policy}, sort_keys=True).encode()).hexdigest()
        authorized = bool(_authorization_binding and _authorization_binding == binding and not missing)
        decision = decide(request, task, self.policy, missing_evidence=missing, known_blockers=known_blockers,
                          authorized=authorized)
        initial_path = decision.execution_path
        grounding = {'repository_evidence': pointers, 'policy_evidence': scoped_policy,
                     'policy_status': task.policy_status if not policy_issues else 'unknown',
                     'policy_scope_reason': task.policy_scope_reason, 'repository_snapshot': snapshot,
                     'retrieved_policy_evidence': retrieved}
        constraints = scoped_policy if task.policy_status == 'applicable' else []
        if decision.execution_path == 'fast':
            spec = ChangeSpecification(developer_request=request, intended_scope=task.scope,
                                       allowed_target_files=list(snapshot['scope_file_sha256']), repository_evidence=pointers,
                                       enterprise_constraints=constraints, acceptance_criteria=task.acceptance_criteria,
                                       required_checks=task.required_checks, repository_snapshot=snapshot)
            handoff = {'kind': 'change_specification', 'input': spec.model_dump()}
        elif decision.execution_path == 'planned':
            # Non-applicability findings still accompany a reviewed plan as sourced advisory scope evidence.
            if progress:
                progress('planning', 'Planner started for the assessed scope.')
            planner_result = self.planner(request, code_context=code, constraints=scoped_policy, model=self.model,
                                          max_repairs=self.policy.planner_attempts - 1,
                                          semantic_review=decision.semantic_review_required,
                                          max_reviews=self.policy.review_calls,
                                          **({'progress': progress} if progress else {}))
            if progress:
                progress('planning', f'Planner finished. Structural validity {planner_result.get("valid")}, semantic verdict {planner_result.get("semantic_review_verdict")}.')
            attempts.append({'stage': 'planning', 'generations': planner_result.get('attempts', 0),
                             'reviews': planner_result.get('review_calls', 0),
                             'structural_valid': bool(planner_result.get('valid')),
                             'semantic_verdict': planner_result.get('semantic_review_verdict'),
                             'draft_history': planner_result.get('generation_history', []),
                             'review_history': planner_result.get('review_history', [])})
            issue = self._check_plan(planner_result, code, scoped_policy, pointers, decision, snapshot)
            if issue:
                decision.blocking_issues.append(issue)
                decision.execution_path = 'human_assisted'
                decision.human_intervention_required = True
                decision.workflow_status = 'blocked'
                decision.recommended_next_action = 'resolve_blockers'
                decision.decision_reasons.append(issue.detail)
            else:
                handoff = {'kind': 'change_plan', 'input': planner_result['plan']}
        if handoff:
            handoff.update(stage='coding', allowed_target_files=list(snapshot['scope_file_sha256']),
                           allowed_create_files=list(snapshot['create_files']),
                           scope=task.scope, acceptance_criteria=task.acceptance_criteria,
                           required_checks=task.required_checks, grounding=grounding,
                           workspace_mode='isolated_patch_only')
            decision.autonomous_execution_allowed = not authorized
            decision.workflow_status = 'handoff_ready'
            decision.recommended_next_action = 'handoff_to_future_coding_agent'

        escalation = None
        if decision.human_intervention_required:
            escalation = {'developer_request': request, 'stage': 'planning' if planner_result else 'assessment',
                          'reason': decision.blocking_issues[0].code, 'blocking_issues': [b.model_dump() for b in decision.blocking_issues],
                          'grounding': grounding, 'attempt_history': attempts,
                          'previous_agent_outputs': {'recorded': previous_outputs, 'planner': planner_result},
                          'suggested_resolution': 'Resolve the specific blockers and reassess against fresh evidence.',
                          'developer_input_required': [b.detail for b in decision.blocking_issues],
                          'continuation_actions': sorted({action for b in decision.blocking_issues
                                                         for action in ESCALATION_ACTIONS.get(b.code, ['clarify', 'cancel'])})}
        if progress and initial_path != 'planned':
            progress('assessing', 'Detailed planning skipped for the fast specification.' if handoff else
                     'Planner and coding skipped because adaptive assessment could not establish an eligible handoff.')
        return {'developer_request': request, 'assessment_source': task.source, 'decision': decision.model_dump(),
                'initial_execution_path': initial_path,
                'grounding': grounding, 'planner': planner_result, 'handoff': handoff, 'escalation': escalation,
                'attempt_history': attempts, 'resolution_history': list(resolution_history),
                'structural_and_review': {'structural_valid': planner_result.get('valid') if planner_result else None,
                                          'semantic_verdict': planner_result.get('semantic_review_verdict') if planner_result else None},
                'human_decision_status': 'required' if escalation else 'authorized' if authorized else 'not_required',
                'authorization_binding': binding,
                'ready_for_coding': handoff is not None,
                **({'retrieved_repository_evidence': code.get('evidence', [])} if progress else {})}

    @staticmethod
    def _check_plan(result, code, constraints, pointers, decision, snapshot):
        try:
            plan = ChangePlan.model_validate(result.get('plan'))
        except ValidationError:
            plan = None
        if plan is None or not result.get('valid') or not validate_plan(plan, code, constraints).valid:
            return Blocker(code='structural_validation', detail='No structurally valid plan after bounded planning.')
        def in_scope(item):
            if item.action == 'modify':
                return item.path in snapshot['scope_file_sha256'] and set(item.evidence) <= set(pointers)
            if item.action == 'create':
                marker = f'request:{item.path}'
                return (item.path in snapshot['create_files'] and marker in item.evidence
                        and bool(set(item.evidence) & set(pointers))
                        and set(item.evidence) <= (set(pointers) | {marker}))
            return False
        if not plan.affected_files or not all(in_scope(item) for item in plan.affected_files):
            return Blocker(code='scope_violation', detail='The generated plan exceeds the verified file or evidence scope.')
        if decision.semantic_review_required and result.get('semantic_review_verdict') != 'pass':
            return Blocker(code='semantic_review', detail='Required semantic review did not pass. Resolve the recorded findings or supply new evidence.')
        return None

    def resume(self, previous, task, resolution: HumanResolution, *, hints=''):
        history = [*previous['resolution_history'], resolution.model_dump()]
        if resolution.action == 'cancel':
            cancelled = {**previous, 'resolution_history': history, 'human_decision_status': 'cancelled',
                         'handoff': None, 'ready_for_coding': False}
            cancelled['decision'] = {**previous['decision'], 'autonomous_execution_allowed': False,
                                      'recommended_next_action': 'none'}
            return cancelled
        persistent = {'known_policy_violation': 'correct_plan', 'policy_conflict': 'resolve_policy'}
        remaining = [Blocker.model_validate(issue) for issue in previous['decision']['blocking_issues']
                     if issue['code'] in persistent and not (resolution.action == persistent[issue['code']]
                     and issue['detail'] in resolution.resolved_details and resolution.notes.strip() and resolution.source.strip())]
        if resolution.action in ('correct_plan', 'resolve_policy'):
            task = task.model_copy(update={'review_requested': True})
        authorized = resolution.action == 'authorize' and bool(resolution.source.strip() and resolution.notes.strip()) and any(
            issue['code'] == 'authorization_required' and issue['detail'] in resolution.resolved_details
            for issue in previous['decision']['blocking_issues']
        )
        return self.run(previous['developer_request'], task, hints=hints, known_blockers=remaining,
                        previous_outputs=previous['planner'] or (previous.get('escalation') or {}).get('previous_agent_outputs'),
                        resolution_history=history,
                        _authorization_binding=previous.get('authorization_binding') if authorized else None)
