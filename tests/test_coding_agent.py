import stat
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

from app.agents import coding_agent, workspace
from app.agents.coding_agent import CodingAgent, TextEdit, _patch_snapshot
from app.agents.decision_engine import Blocker, DecisionPolicy
from app.llm.cloudflare import StructuredOutputError
from test_adaptive_workflow import REQUEST, assessment, harness


class Model:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.prompts = []

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        self.prompts.append(prompt)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def proposal(path='a.py', old='    return 1', new='    # Return the documented value.\n    return 1', **fields):
    return {'edits': [{'path': path, 'old': old, 'new': new, **fields}]}


def test_fast_patch_replay_scope_and_original_preservation(harness, tmp_path):
    workflow, planner_calls, _ = harness
    model = Model(proposal())
    original = (workflow.root / 'a.py').read_bytes()
    result = CodingAgent(model).run(workflow, REQUEST, assessment())
    coding = result['coding']
    assert not planner_calls and len(model.prompts) == 1
    assert result['human_decision_status'] == 'not_required' and coding['ready_for_p5']
    assert coding['scope_validation_passed'] and coding['syntax_validation_passed']
    assert coding['applied_in_isolation'] and coding['patch_reproduced']
    assert coding['behavioral_testing_status'] == 'pending'
    assert coding['affected_files'][0]['added_lines'] == 1
    assert workspace.digest(coding['patch'].encode()) == coding['patch_sha256']
    replay = tmp_path / 'verification'
    workspace.materialize(replay, {'a.py': original})
    workspace.replay(replay, coding['patch'].encode())
    assert workspace.digest((replay / 'a.py').read_bytes()) == coding['patched_files_sha256']['a.py']
    assert (workflow.root / 'a.py').read_bytes() == original


def test_planned_handoff_and_dependency_order(harness):
    workflow, calls, _ = harness
    planner = workflow.planner

    def with_dependencies(*args, **kwargs):
        result = planner(*args, **kwargs)
        result['semantic_review'] = {'verdict': 'pass'}
        result['plan']['steps'].insert(0, {'id': 'S2', 'description': 'Finish the edit', 'files': ['a.py'],
                                         'depends_on': ['S1'], 'acceptance_criteria': 'Finish text edit'})
        return result

    workflow.planner = with_dependencies
    model = Model({'edits': [proposal(old='    # First', new='    # Final', step_id='S2')['edits'][0],
                             proposal(new='    # First\n    return 1', step_id='S1')['edits'][0]]})
    result = CodingAgent(model).run(workflow, REQUEST, assessment(dependencies='cross_file'))
    assert len(calls) == 1 and calls[0]['semantic_review']
    assert result['coding']['ready_for_p5']
    assert result['coding']['affected_files'][0]['step_ids'] == ['S1', 'S2']


@pytest.mark.parametrize('blocker,task', [
    (Blocker(code='known_policy_violation', detail='Recorded contradiction'), assessment()),
    (None, assessment(risk='high')),
    (None, assessment(policy_status='unknown')),
])
def test_no_coding_for_blocked_results(harness, blocker, task):
    workflow, calls, _ = harness
    model = Model()
    result = CodingAgent(model).run(workflow, REQUEST, task, known_blockers=[blocker] if blocker else [])
    assert result['coding'] is None and result['escalation'] and not calls and not model.prompts


def test_handoff_cannot_pass_on_booleans_or_stale_source(harness):
    workflow, _, _ = harness
    task = assessment()
    adaptive = workflow.run(REQUEST, task)
    model = Model()
    agent = CodingAgent(model)
    adaptive['human_decision_status'] = 'required'
    assert not agent._execute(adaptive, task, workflow.root).ready_for_p5
    adaptive['human_decision_status'] = 'not_required'
    path = workflow.root / 'a.py'
    path.write_bytes(path.read_bytes() + b'# snapshot changed\n')
    result = agent._execute(adaptive, task, workflow.root)
    assert result.attempts == 0 and 'stale' in result.blocking_issues[0] and not model.prompts
    with pytest.raises(TypeError):
        agent.run(SimpleNamespace(run=lambda *a: adaptive), REQUEST, task)


@pytest.mark.parametrize('path', ['../a.py', '/a.py', 'C:/a.py', '//server/share/a.py', 'A.py',
                                  'a.py.', 'src/.env', '.git/config', 'CON.txt', 'other.py'])
def test_non_scoped_alias_and_protected_paths_rejected(harness, path):
    workflow, _, _ = harness
    original = (workflow.root / 'a.py').read_bytes()
    result = CodingAgent(Model(proposal(path)), max_attempts=1).run(workflow, REQUEST, assessment())['coding']
    assert not result['patch'] and not result['ready_for_p5']
    assert (workflow.root / 'a.py').read_bytes() == original


@pytest.mark.parametrize('fields', [{'action': 'create'}, {'action': 'delete'}, {'rename_to': 'b.py'}])
def test_file_creation_deletion_and_rename_are_invalid_proposals(harness, fields):
    workflow, _, _ = harness
    result = CodingAgent(Model(proposal(**fields)), max_attempts=1).run(workflow, REQUEST, assessment())['coding']
    assert result['status'] == 'failed' and not result['patch']


def test_bounded_repair_recovers_from_malformed_mismatch_and_syntax(harness):
    workflow, _, _ = harness
    model = Model(StructuredOutputError('bad json'), proposal(old='does not exist'), proposal())
    result = CodingAgent(model, max_attempts=9).run(workflow, REQUEST, assessment())['coding']
    assert result['attempts'] == 3 and result['ready_for_p5'] and len(result['errors']) == 2
    assert 'must match exactly once' in model.prompts[2]
    model = Model(proposal(new='    if '), proposal(new='    return 2'), proposal(new='    if '))
    result = CodingAgent(model).run(workflow, REQUEST, assessment())['coding']
    assert result['attempts'] == 3 and not result['ready_for_p5']
    assert any('syntax failed' in e for e in result['errors']) and any('Editorial scope' in e for e in result['errors'])


def test_scope_expansion_requests_reassessment_without_a_patch(harness):
    workflow, _, _ = harness
    result = CodingAgent(Model(proposal('outside.py')), max_attempts=1).run(workflow, REQUEST, assessment())
    assert result['coding_escalation']['reason'] == 'reassess_scope'
    assert result['coding']['scope_expansion_requested'] == ['outside.py'] and not result['coding']['patch']


def test_structured_scope_expansion_preserves_evidence_without_authorizing_writes(harness):
    workflow, _, _ = harness
    detail = {'path': 'outside.py', 'symbol': 'helper',
              'repository_evidence': ['outside.py:L1-2'],
              'reason': 'The original scoped function delegates to this helper.',
              'dependencies': ['a.py'], 'enterprise_constraints': ['AP-1'],
              'updated_risk': 'medium'}
    result = CodingAgent(Model({'scope_expansion': [detail]}), max_attempts=1).run(
        workflow, REQUEST, assessment())
    assert result['coding']['scope_expansion_details'] == [detail]
    assert result['coding']['scope_expansion_requested'] == ['outside.py']
    assert result['coding']['patch'] is None


def test_fast_task_that_needs_planning_returns_without_applying_edits(harness):
    workflow, calls, _ = harness
    model = Model({**proposal(), 'requires_planning': True})
    result = CodingAgent(model).run(workflow, REQUEST, assessment())
    assert not calls and result['coding_escalation']['reason'] == 'reassess_for_planning'
    assert not result['coding']['patch'] and not result['coding']['ready_for_p5']


def test_required_uncertain_review_prevents_coding(harness):
    workflow, calls, _ = harness
    planner = workflow.planner
    workflow.planner = lambda *args, **kwargs: {**planner(*args, **kwargs), 'semantic_review_verdict': 'uncertain'}
    model = Model()
    result = CodingAgent(model).run(workflow, REQUEST, assessment(dependencies='cross_file'))
    assert len(calls) == 1 and result['coding'] is None and not model.prompts


def test_workspace_inventory_rejects_created_and_missing_files(tmp_path):
    root = tmp_path / 'copy'
    original = {'a.py': b'# content\r\n'}
    workspace.materialize(root, original)
    (root / 'extra.py').write_text('extra', encoding='utf-8')
    with pytest.raises(workspace.WorkspaceError, match='Unexpected workspace file'):
        workspace.inspect(root, original)
    (root / 'extra.py').unlink()
    (root / 'a.py').rename(root / 'b.py')
    with pytest.raises(workspace.WorkspaceError):
        workspace.inspect(root, original)


def test_authorized_create_in_existing_empty_parent_replays_without_source_writes(tmp_path):
    source = tmp_path / 'source'
    (source / 'package').mkdir(parents=True)
    original = {'a.py': b'value = 1\n'}
    workspace.materialize(source / 'snapshot', original)
    assert workspace.safe_new_file(source, 'package/new.py') == source / 'package/new.py'
    with TemporaryDirectory() as temporary:
        patch, after, checked = _patch_snapshot(
            Path(temporary), original,
            [TextEdit(path='package/new.py', action='create', old='', new='value = 2\n')],
            False, ['package/new.py'])
    assert checked == ['package/new.py']
    assert after['package/new.py'] == b'value = 2\n'
    assert b'new file mode 100644' in patch
    assert not (source / 'package/new.py').exists()


@pytest.mark.parametrize('name', ['../escape.py', '/absolute.py', 'C:/device.py',
                                      '//server/share.py', 'package\\new.py', 'CON.py'])
def test_create_rejects_unsafe_paths(tmp_path, name):
    (tmp_path / 'package').mkdir()
    with pytest.raises(workspace.WorkspaceError):
        workspace.safe_new_file(tmp_path, name)


def test_create_rejects_existing_case_collision_and_missing_parent(tmp_path):
    (tmp_path / 'package').mkdir()
    (tmp_path / 'package' / 'Existing.py').write_text('x', encoding='utf-8')
    for name in ('package/Existing.py', 'package/existing.py', 'missing/new.py'):
        with pytest.raises(workspace.WorkspaceError):
            workspace.safe_new_file(tmp_path, name)


def test_windows_reparse_attribute_is_rejected(tmp_path, monkeypatch):
    real = tmp_path / 'real'
    real.mkdir()
    (real / 'a.py').write_bytes(b'x')
    original_lstat = Path.lstat

    def reparse(self):
        info = original_lstat(self)
        if self == real / 'a.py':
            return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        return info

    monkeypatch.setattr(Path, 'lstat', reparse)
    with pytest.raises(workspace.WorkspaceError, match='reparse'):
        workspace.safe_file(real, 'a.py')


def test_existing_symlink_path_is_rejected(tmp_path):
    real = tmp_path / 'real'
    real.mkdir()
    (real / 'a.py').write_bytes(b'x')
    try:
        (tmp_path / 'escape').symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip('Windows symlinks are unavailable for this process.')
    with pytest.raises(workspace.WorkspaceError, match='reparse'):
        workspace.safe_file(tmp_path, 'escape/a.py')


def test_configured_credential_never_reaches_model_or_artifact(harness, monkeypatch):
    workflow, _, _ = harness
    monkeypatch.setenv('CLOUDFLARE_API_TOKEN', 'test-credential-for-redaction')
    model = Model()
    task = assessment(acceptance_criteria=['Do not echo test-credential-for-redaction'])
    result = CodingAgent(model).run(workflow, REQUEST, task)
    assert not model.prompts and not result['coding']['ready_for_p5']
    assert 'test-credential-for-redaction' not in repr(result)
