import pytest

from app.agents.adaptive_workflow import AdaptiveWorkflow, HumanResolution
from app.agents.decision_engine import Blocker, DecisionPolicy, TaskAssessment
from app.agents.orchestrator import AgentOrchestrator
from app.query.router import QueryRouter


REQUEST = 'CHANGE_REQUEST: Correct the local function documentation.'
RULE = {'id': 'C1', 'rule': 'P1. Preserve executable behavior for editorial edits.', 'source': 'policy.md'}
REVIEW = {'semantic_review_verdict': 'pass', 'review_calls': 1}


def assessment(**changes):
    values = dict(source='Scoped test assessment', scope='Update the docstring.', target_files=['a.py'],
                  acceptance_criteria=['Meaning and behavior are retained.'], required_checks=['Parse the file.'],
                  kind='editorial', dependencies='local', test_scope='targeted', risk='low',
                  policy_status='applicable', policy_source='policy.md', policy_markers=['P1.'],
                  policy_scope_reason='P1 covers editorial changes.')
    return TaskAssessment(**{**values, **changes})


@pytest.fixture
def harness(tmp_path):
    (tmp_path / 'a.py').write_text('def fn():\n    return 1\n', encoding='utf-8')
    records = {'a.py:L1-2': {'file_path': 'a.py', 'start_line': 1, 'end_line': 2, 'source': 'def fn():\n    return 1'}}
    code = {'files': {'a.py'}, 'symbols': {'fn'}, 'symbol_files': {'fn': {'a.py'}},
            'evidence': list(records), 'citation_records': records, 'file_lines': {'a.py': 2}}
    calls = []

    def planner(request, **kwargs):
        calls.append(kwargs)
        return {'valid': True, 'attempts': 1, **REVIEW, 'plan': {
            'task_summary': 'Edit source documentation', 'affected_files': [
                {'path': 'a.py', 'action': 'modify', 'reason': 'Documentation edit', 'evidence': ['a.py:L1-2']}],
            'steps': [{'id': 'S1', 'description': 'Edit docstring', 'files': ['a.py'], 'constraint_ids': ['C1'],
                       'acceptance_criteria': 'Documentation corrected'}], 'tests': {}}}

    workflow = AdaptiveWorkflow(None, None, repository_root=tmp_path, code_lookup=lambda *a, **kw: code,
                                policy_lookup=lambda *a: [RULE], planner=planner)
    return workflow, calls, code


def test_fast_handoff_needs_no_planner_or_human_and_keeps_provenance(harness):
    workflow, calls, _ = harness
    result = workflow.run(REQUEST, assessment())
    assert not calls
    assert result['decision']['execution_path'] == 'fast' and result['ready_for_coding']
    assert result['human_decision_status'] == 'not_required' and result['escalation'] is None
    assert result['decision']['decision_reasons'] and result['decision']['evidence_sufficient']
    spec = result['handoff']['input']
    assert spec['allowed_target_files'] == ['a.py'] and spec['repository_evidence'] == ['a.py:L1-2']
    assert spec['enterprise_constraints'] == [RULE] and len(spec['repository_snapshot']['scope_file_sha256']['a.py']) == 64


def test_planned_create_requires_exact_request_path_and_existing_evidence(harness):
    workflow, _, _ = harness
    def create_plan(request, **kwargs):
        return {'valid': True, 'attempts': 1, **REVIEW, 'plan': {
            'task_summary': 'Add a documented helper',
            'affected_files': [{'path': 'new.py', 'action': 'create', 'reason': 'Add helper',
                                'evidence': ['a.py:L1-2', 'request:new.py']}],
            'steps': [{'id': 'S1', 'description': 'Create helper', 'files': ['new.py'],
                       'constraint_ids': ['C1'], 'acceptance_criteria': 'Helper parses'}],
            'tests': {}}}
    workflow.planner = create_plan
    task = assessment(create_files=['new.py'])
    result = workflow.run(REQUEST + ' Add new.py.', task)
    assert result['ready_for_coding']
    assert result['handoff']['allowed_create_files'] == ['new.py']
    assert not (workflow.root / 'new.py').exists()

    unrequested = workflow.run(REQUEST, task)
    assert not unrequested['ready_for_coding']
    assert unrequested['escalation']

    def missing_request_marker(request, **kwargs):
        output = create_plan(request, **kwargs)
        output['plan']['affected_files'][0]['evidence'] = ['a.py:L1-2']
        return output
    workflow.planner = missing_request_marker
    missing = workflow.run(REQUEST + ' Add new.py.', task)
    assert not missing['ready_for_coding']


@pytest.mark.parametrize('task,prompt,review', [
    (assessment(dependencies='cross_file'), REQUEST, True),
    (assessment(kind='unknown'), REQUEST, True),
    (assessment(), 'PLAN: Correct the documentation.', False),
    (assessment(), 'Provide an implementation plan for correcting the documentation.', False),
])
def test_planned_and_explicit_paths_invoke_only_one_planner(harness, task, prompt, review):
    workflow, calls, _ = harness
    result = workflow.run(prompt, task)
    assert len(calls) == 1 and calls[0]['semantic_review'] is review
    assert result['decision']['execution_path'] == 'planned' and result['ready_for_coding']
    assert result['handoff']['kind'] == 'change_plan' and result['human_decision_status'] == 'not_required'


@pytest.mark.parametrize('task,code', [
    (assessment(risk_factors=['auth']), 'authorization_required'),
    (assessment(risk='unknown'), 'risk_unknown'),
    (assessment(policy_conflicts=['Two authorities disagree.']), 'policy_conflict'),
    (assessment(ambiguous_requirements=['Success is unspecified.']), 'requirements'),
    (assessment(policy_status='unknown'), 'missing_evidence'),
])
def test_unresolved_intake_goes_to_human_without_model(harness, task, code):
    workflow, calls, _ = harness
    result = workflow.run(REQUEST, task)
    assert not calls and not result['ready_for_coding'] and result['handoff'] is None
    assert result['decision']['execution_path'] == 'human_assisted'
    assert code in {b['code'] for b in result['escalation']['blocking_issues']}


@pytest.mark.parametrize('missing', ['repository', 'policy'])
def test_missing_evidence_exhausts_only_bounded_retrieval(harness, missing):
    workflow, calls, code = harness
    hints = []
    if missing == 'repository':
        workflow.code_lookup = lambda *a, **kw: hints.append(kw['repository_hints']) or {}
    else:
        workflow.policy_lookup = lambda *a: hints.append(a[0]) or []
    result = workflow.run(REQUEST, assessment(), hints='fn')
    assert not calls and not result['ready_for_coding']
    assert len(hints) == len(result['attempt_history']) == 2 and hints[0] != hints[1]
    assert result['decision']['missing_evidence']


def test_cited_non_applicability_is_distinct_from_no_policy(harness):
    workflow, calls, _ = harness
    exemption = {**RULE, 'rule': 'EX-1. Comment-only edits are exempt from this policy.'}
    workflow.policy_lookup = lambda *a: [exemption]
    result = workflow.run(REQUEST, assessment(policy_status='verified_not_applicable', policy_markers=['EX-1.'],
                                              policy_scope_reason='The retrieved exemption covers this edit.'))
    assert not calls and result['ready_for_coding']
    assert result['handoff']['input']['enterprise_constraints'] == []
    assert result['grounding']['policy_evidence'] == [exemption]


def test_applicable_rule_cannot_be_relabelled_as_an_exemption(harness):
    workflow, calls, _ = harness
    result = workflow.run(REQUEST, assessment(policy_status='verified_not_applicable'))
    assert not calls and not result['ready_for_coding']
    assert 'explicit exemption' in result['decision']['missing_evidence'][0]


def test_can_resume_after_human_supplies_missing_policy(harness):
    workflow, calls, _ = harness
    lookup = workflow.policy_lookup
    workflow.policy_lookup = lambda *a: []
    blocked = workflow.run(REQUEST, assessment())
    workflow.policy_lookup = lookup
    resumed = workflow.resume(blocked, assessment(), HumanResolution(action='supply_evidence', source='Ticket 123',
                                                                    notes='Loaded the required standard.'))
    assert not calls and resumed['ready_for_coding']
    assert resumed['resolution_history'][0]['source'] == 'Ticket 123'


def test_high_risk_authorization_is_explicit_bound_to_scope_and_requires_review(harness):
    workflow, calls, _ = harness
    task = assessment(risk='high')
    blocked = workflow.run(REQUEST, task)
    detail = blocked['decision']['blocking_issues'][0]['detail']
    resolution = HumanResolution(action='authorize', source='Maintainer record', notes='Authorized for this scope only.',
                                 resolved_details=[detail])
    changed = workflow.resume(blocked, task.model_copy(update={'scope': 'Different scope'}), resolution)
    assert not calls and not changed['ready_for_coding']
    approved = workflow.resume(blocked, task, resolution)
    assert len(calls) == 1 and calls[0]['semantic_review']
    assert approved['ready_for_coding'] and approved['human_decision_status'] == 'authorized'
    assert not approved['decision']['autonomous_execution_allowed']


@pytest.mark.parametrize('patch,code', [({'valid': False}, 'structural_validation'),
                                        ({'semantic_review_verdict': 'uncertain'}, 'semantic_review')])
def test_failed_bounded_plan_or_required_review_escalates(harness, patch, code):
    workflow, calls, _ = harness
    original = workflow.planner
    workflow.planner = lambda *a, **kw: {**original(*a, **kw), **patch, 'attempts': 2, 'review_calls': 1}
    workflow.policy = DecisionPolicy(planner_attempts=2, review_calls=1)
    result = workflow.run(REQUEST, assessment(dependencies='cross_file'))
    assert len(calls) == 1 and calls[0]['max_repairs'] == 1 and calls[0]['max_reviews'] == 1
    assert result['escalation']['reason'] == code and result['handoff'] is None
    assert result['escalation']['attempt_history'][-1]['generations'] == 2


def test_recorded_redirect_contradiction_cannot_be_overridden_by_model(harness):
    workflow, calls, _ = harness
    finding = Blocker(code='known_policy_violation', detail='No-follow still exposes blocked PreparedRequest via _next.',
                      source='Recorded independent review')
    previous = workflow.run(REQUEST, assessment(), known_blockers=[finding], previous_outputs={'valid': True})
    assert not calls and previous['escalation']['previous_agent_outputs']['recorded']['valid']
    resumed = workflow.resume(previous, assessment(), HumanResolution(source='Review log', notes='Retrying', action='retry'))
    assert not calls and not resumed['ready_for_coding']
    assert resumed['resolution_history'][0]['source'] == 'Review log'
    assert 'correct_plan' in resumed['escalation']['continuation_actions']


def test_changed_source_invalidates_index_evidence(harness):
    workflow, calls, _ = harness
    (workflow.root / 'a.py').write_text('def fn():\n    return 2\n', encoding='utf-8')
    result = workflow.run(REQUEST, assessment())
    assert not calls and not result['ready_for_coding']
    assert 'matches the current source' in result['decision']['missing_evidence'][0]


def test_orchestrator_preserves_existing_qa_router_and_missing_plan_context():
    orchestrator = AgentOrchestrator(QueryRouter())
    assert orchestrator.run('Where is Session defined?', adaptive=assessment())['agent'] == 'locator'
    assert orchestrator.run('Generate an implementation plan for the documentation.')['agent'] == 'planner'
