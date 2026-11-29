import copy
import json

import pytest

from app.agents.coding_agent import CodingAgent, CodingResult
from app.agents.test_runner import TestRun, TrustedTestRunner
from app.agents.testing_agent import Check, TestProposal, TestingAgent, _acceptance_source_context, compare, select_checks, validate_generated_test, verify_handoff
from app.agents.workspace import WorkspaceError, digest
from test_adaptive_workflow import REQUEST, assessment, harness
from test_coding_agent import Model, proposal


NODE = 'tests/test_profile.py::test_value'
DOC_NODE = 'tests/test_profile.py::test_doc'


class Profile:
    def __init__(self, body='assert actual() == 1', expected='pass', *, selected=NODE):
        self.code = ('import os\nfrom a import fn as actual\n\n'
                     'def test_value():\n    assert "CLOUDFLARE_API_TOKEN" not in os.environ\n    ' + body + '\n\n'
                     'def test_doc():\n    assert actual() == 1\n')
        self.available_tests = {selected: Check(selected, expected)}
        self.required = [selected]
        self.policy_checks = {'P1.': [selected]}
        self._variants = set()

    def prepare(self, root, original, patched):
        # Static test fixture pins the only admitted values, independently of the patch payload.
        permitted = {b'def fn():\n    return 1\n', b'def fn():\n    return 2\n',
                     b'def fn():\n    # Return the documented value.\n    return 1\n'}
        self._variants = permitted
        test = {'tests/test_profile.py': self.code.encode()}
        return {**original, **test}, {**patched, **test}

    def permits_execution(self, files):
        return (files.keys() == {'a.py', 'tests/test_profile.py'}
                and files['a.py'].replace(b'\r\n', b'\n') in self._variants)


def handoff(harness, edit=None, task=None):
    workflow, _, _ = harness
    return CodingAgent(Model(edit or proposal())).run(workflow, REQUEST, task or assessment())


def test_verified_patch_collects_real_pass_to_pass_and_hands_off(harness, monkeypatch):
    workflow, _, _ = harness
    monkeypatch.setenv('CLOUDFLARE_API_TOKEN', 'synthetic-for-environment-guard')
    original = (workflow.root / 'a.py').read_bytes()
    payload = handoff(harness)
    result = TestingAgent(Profile()).run(payload, workflow.root)
    assert result['eligible_for_completion'] and not result['human_escalation_required']
    assert result['baseline']['collected'] == [NODE] == result['patched']['collected']
    assert result['comparison']['unchanged_passes'] == [NODE]
    assert result['policy_verification'][0]['status'] == 'verified_by_check'
    assert (workflow.root / 'a.py').read_bytes() == original
    assert 'synthetic-for-environment-guard' not in json.dumps(result)


def test_fail_to_pass_and_regression_feedback_reuses_p4_with_one_call(harness):
    workflow, _, _ = harness
    task = assessment(kind='localized_behavior')
    model = Model(proposal(new='    return 2'), proposal())
    result = CodingAgent(model).run(workflow, REQUEST, task, testing_agent=TestingAgent(Profile(), repair_cycles=1))
    testing = result['testing']
    assert testing['status'] == 'passed' and testing['model_call_counts']['repair'] == 1
    assert testing['repair_history'][0]['patched']['outcomes'][NODE]['status'] == 'failed'
    assert NODE in model.prompts[1] and 'previous_patch_sha256' in model.prompts[1]
    assert testing['patch_sha256'] != result['coding']['patch_sha256']
    result = TestingAgent(Profile('assert actual() == 2', 'fail')).run(
        handoff(harness, proposal(new='    return 2'), task), workflow.root)
    assert result['eligible_for_completion'] and result['comparison']['resolved_failures'] == [NODE]


@pytest.mark.parametrize('change', ['tamper', 'rehash', 'stale', 'protected', 'authorization', 'manifest'])
def test_invalid_patch_never_reaches_execution(harness, change):
    workflow, _, _ = harness
    payload = handoff(harness)
    if change in ('tamper', 'rehash'):
        payload['coding']['patch'] += '# unrelated\n'
        if change == 'rehash':
            payload['coding']['patch_sha256'] = digest(payload['coding']['patch'].encode())
    elif change == 'protected':
        payload['coding']['edits'][0]['path'] = 'tests/test_profile.py'
    elif change == 'authorization':
        payload['human_decision_status'] = 'required'
    elif change == 'manifest':
        payload['coding']['affected_files'][0]['added_lines'] = 99
    else:
        (workflow.root / 'a.py').write_bytes(b'# stale\n')
    result = TestingAgent(Profile()).run(payload, workflow.root)
    assert result['status'] == 'blocked' and result['baseline'] is None


def test_existing_failure_and_missing_or_skipped_required_tests(harness):
    workflow, _, _ = harness
    payload = handoff(harness)
    failed = TestingAgent(Profile('assert False, "existing"')).run(payload, workflow.root)
    assert failed['failure_category'] == 'existing_baseline_defect'
    assert failed['comparison']['introduced_failures'] == []
    skipped = TestingAgent(Profile('import pytest; pytest.skip("unavailable")')).run(payload, workflow.root)
    assert skipped['status'] == 'incomplete' and not skipped['eligible_for_completion']
    assert skipped['patched']['outcomes'][NODE]['status'] == 'skipped'
    missing = TestingAgent(Profile(selected='tests/test_profile.py::test_missing')).run(payload, workflow.root)
    assert missing['status'] == 'incomplete' and not missing['eligible_for_completion']


def test_timeout_environment_and_unapproved_source_are_distinct(harness, monkeypatch):
    workflow, _, _ = harness
    payload = handoff(harness)
    timeout = TestingAgent(Profile('import time; time.sleep(8)'), runner=TrustedTestRunner(timeout=1)).run(payload, workflow.root)
    assert timeout['failure_category'] == 'test_timeout' and not timeout['eligible_for_completion']
    import app.agents.test_runner as runner
    with monkeypatch.context() as temporary:
        def unavailable(*args, **kwargs):
            raise OSError('Missing process')
        temporary.setattr(runner.subprocess, 'Popen', unavailable)
        outcome = TrustedTestRunner().run({'a.py': b'text'}, [NODE], trusted_profile=type('Pinned', (), {
            'permits_execution': lambda *_: True, 'available_tests': {NODE}})())
    assert outcome.status == 'environment_error'
    assert TrustedTestRunner().run({}, [NODE + ';exit'], trusted_profile=Profile()).status == 'blocked'


def test_graph_discovery_and_actual_suggested_node_resolution(harness):
    from types import SimpleNamespace
    data = CodingResult.model_validate(handoff(harness)['coding'])
    data.existing_tests = ['test_value', 'invented_test']
    graph = SimpleNamespace(chunks={'id': {'file_path': 'a.py', 'start_line': 1, 'end_line': 2}},
                            find_related_tests=lambda _: [{'name': 'test_doc'}])
    profile = Profile()
    profile.available_tests[DOC_NODE] = Check(DOC_NODE)
    selected, report = select_checks(data, profile, graph)
    assert selected == [NODE, DOC_NODE] and report['missing_suggestions'] == ['invented_test']


def test_generated_tests_are_filtered_and_not_executed_without_isolation(harness):
    workflow, _, _ = harness
    payload = handoff(harness)
    coding = CodingResult.model_validate(payload['coding'])
    values = {'test_id': 'test_one', 'target_behavior': 'Check local result', 'evidence_refs': coding.repository_evidence,
              'acceptance_criterion': coding.acceptance_criteria[0], 'code': 'def test_one():\n    assert 1 == 1\n',
              'expected_original': 'fail', 'expected_patched': 'pass'}
    with pytest.raises(ValueError, match='imports'):
        validate_generated_test(TestProposal(**{**values, 'code': 'import os\n' + values['code']}), coding)
    model = Model(values)
    result = TestingAgent(Profile('import pytest; pytest.skip("unavailable")'), proposal_model=model).run(payload, workflow.root)
    assert len(model.prompts) == 1 and result['generated_tests'][0]['status'] == 'not_executed'
    assert not result['eligible_for_completion']


def test_global_repair_bound_and_stale_scope_rejection(harness):
    workflow, _, _ = harness
    payload = handoff(harness, proposal(new='    return 2'), assessment(kind='localized_behavior'))
    repair = []

    def same(*args):
        repair.append(args)
        return payload

    result = TestingAgent(Profile(), repair_cycles=99).run(payload, workflow.root, repair=same)
    assert len(repair) == result['model_call_counts']['repair'] == 2 and not result['eligible_for_completion']
    changed = copy.deepcopy(payload)
    changed['handoff']['scope'] = 'Unapproved broader scope'
    result = TestingAgent(Profile()).run(payload, workflow.root, repair=lambda *_: changed)
    assert 'single-call repair budget' in result['blocking_issues'][-1]


def test_comparison_tracks_collection_and_skips():
    base = TestRun(status='completed', collected=['a', 'b'], outcomes={'a': {'status': 'passed'}, 'b': {'status': 'skipped'}})
    patched = TestRun(status='completed', collected=['b', 'c'], outcomes={'b': {'status': 'passed'}, 'c': {'status': 'passed'}})
    assert compare(base, patched)['changed_collection'] == ['a', 'c']
    assert compare(base, patched)['changed_skip_behavior'] == ['b']


def test_held_out_failure_does_not_leak_to_repair(harness):
    workflow, _, _ = harness
    payload = handoff(harness, proposal(new='    return 2'), assessment(kind='localized_behavior'))
    profile = Profile()
    profile.available_tests[NODE] = Check(NODE, repair_feedback_allowed=False)
    called = []
    result = TestingAgent(profile).run(payload, workflow.root, repair=lambda *x: called.append(x))
    assert result['failure_category'] == 'implementation_defect' and not called
    assert 'held-out' in result['blocking_issues'][-1]


def test_acceptance_context_uses_bounded_cited_original_lines():
    source = ('line\n' * 40000 + 'relevant behavior\n').encode()
    pointer = 'src/click/core.py:L40001-40001'
    excerpts = _acceptance_source_context({'src/click/core.py': source}, [pointer, 'src/other.py:L1-2'])
    assert excerpts == {pointer: '40001: relevant behavior'}


def test_generated_test_can_read_docstring_but_no_other_dunder():
    values = {'test_id': 'test_docstring', 'target_behavior': 'Documentation text',
              'evidence_refs': ['src/click/core.py:L1-2'],
              'acceptance_criterion': 'The docstring is corrected.',
              'expected_original': 'fail', 'expected_patched': 'pass'}
    from types import SimpleNamespace
    scope = SimpleNamespace(repository_evidence=values['evidence_refs'],
                            enterprise_constraints=[], acceptance_criteria=[values['acceptance_criterion']])
    validate_generated_test(TestProposal(**values, code='import requests\n\ndef test_docstring():\n    assert requests.__doc__\n'), scope)
    with pytest.raises(ValueError):
        validate_generated_test(TestProposal(**values, code='import requests\n\ndef test_docstring():\n    assert requests.__dict__\n'), scope)
