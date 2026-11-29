import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.workflows.api import Workflows
from app.workflows.engine import ARCHIVES, archive, archive_availability
from app.workflows import engine
from app.agents.decision_engine import TaskAssessment
from app.workflows.store import Conflict, RunStore
from app.workflows.workspace import Workspace
from app.agents.workspace import WorkspaceError, digest
from workflow_contract_fixture import fast_result, planned_result


BASE = '/api/v1/workflows'
HEADERS = {'X-Workflow-Client': 'local'}
FIXED = {'consistent': True, 'stale_files': [], 'snapshot_id': 'source-1'}


def test_scope_expansion_requires_trusted_developer_named_path_and_details(tmp_path, monkeypatch):
    (tmp_path / 'a.py').write_text('x = 1\n', encoding='utf-8')
    (tmp_path / 'helper.py').write_text('y = 2\n', encoding='utf-8')
    monkeypatch.setattr(engine, 'VENDOR', tmp_path)
    task = TaskAssessment(target_files=['a.py'], scope='Change a.py', policy_status='applicable')
    detail = {'path': 'helper.py', 'symbol': 'y', 'repository_evidence': ['helper.py:L1-1'],
              'reason': 'The scoped file depends on this value.', 'dependencies': ['a.py'],
              'enterprise_constraints': ['AP-1'], 'updated_risk': 'medium'}
    expanded = engine._authorized_expansion(task, 'Update a.py and helper.py', ['helper.py'], [detail])
    assert expanded.target_files == ['a.py', 'helper.py'] and expanded.planning_requested
    assert engine._authorized_expansion(task, 'Update a.py', ['helper.py'], [detail]) is None
    assert engine._authorized_expansion(task, 'Update a.py and helper.py', ['helper.py'], []) is None
    assert engine._authorized_expansion(task, 'Update a.py and helper.py', ['helper.py'],
                                        [{**detail, 'updated_risk': 'high'}]) is None


def test_click_workspace_and_persisted_run_binding(tmp_path):
    service = Workflows(tmp_path / 'click-runs.db', runner=worker, workspace=Workspace)
    with TestClient(create_app(workflows=lambda: service), base_url='http://127.0.0.1',
                    client=('127.0.0.1', 50123)) as client:
        click = client.get(BASE + '/workspace', params={'repository': 'click'}).json()
        assert click['name'] == 'click' and click['consistent'] and not click['stale_files']
        assert click['chunk_count'] == 921
        source = client.get(BASE + '/workspace/source',
                            params={'repository': 'click', 'path': 'src/click/core.py'}).json()
        assert 'class Context' in source['source']
        assert client.get(BASE + '/workspace/source',
                          params={'repository': 'click', 'path': 'src/requests/adapters.py'}).status_code == 404
        created = launch(client, {'repository': 'click', 'text': 'Clarify Context documentation'})
        flush(service)
        run = detail(client, created)
        assert run['input']['repository'] == 'click' and run['snapshot'] == click['snapshot_id']
        assert client.get(BASE).json()[0]['repository'] == 'click'
        assert client.post(BASE, headers=HEADERS, json={
            'repository': 'click', 'template': 'editorial'}).status_code == 422
        assert client.post(BASE, headers=HEADERS, json={
            'repository': 'outside', 'text': 'Change code'}).status_code == 422
    service.pool.shutdown()


class Snapshot:
    def __init__(self):
        self.metadata = FIXED.copy()

    def snapshot(self):
        return self.metadata.copy()


def worker(request, emit):
    """Synthetic API contract data with explicit stage boundaries."""
    emit('assessing', 'Completed repository and policy retrieval.')
    if request['template']:
        if request['plan']:
            emit('planning', 'Planner started.')
            emit('reviewing', 'Semantic review.')
            emit('planning', 'Planner finished.')
            emit('coding', 'Coding started.')
            emit('validating_patch', 'Patch checked.')
            return planned_result()
        emit('coding', 'Fast specification used.')
        emit('validating_patch', 'Patch checked.')
        emit('testing', 'Trusted checks finished.')
        return fast_result()
    code = 'known_policy_violation' if 'downgrade' in request['text'] else 'missing_evidence'
    issue = {'code': code, 'detail': 'Unresolved evidence.'}
    return {'decision': {'blocking_issues': [issue]}, 'escalation': {'stage': 'assessment', 'blocking_issues': [issue]}}


@pytest.fixture
def configured(tmp_path):
    snapshot = Snapshot()
    service = Workflows(tmp_path / 'runs.db', runner=worker, workspace=lambda: snapshot)
    with TestClient(create_app(workflows=lambda: service), base_url='http://127.0.0.1',
                    client=('127.0.0.1', 50123)) as client:
        yield client, service, snapshot
        service.pool.shutdown()


def launch(client, body, expected=202):
    response = client.post(BASE, json=body, headers=HEADERS)
    assert response.status_code == expected
    record = response.json()
    if expected == 202:
        assert 'events' in record and 'intervention' in record
    return record


def detail(client, created):
    response = client.get(f'{BASE}/{created["id"]}')
    assert response.status_code == 200
    return response.json()


def flush(service):
    service.pool.submit(lambda: None).result(timeout=15)


def test_fast_path_history_and_verified_download(configured):
    client, service, _ = configured
    created = launch(client, {'template': 'editorial'})
    flush(service)
    run = detail(client, created)
    assert run['mode'] == 'live' and run['state'] == 'completed'
    assert run['result']['synthetic_fixture'] is True
    assert run['metrics']['planner_invocations'] == 0
    assert [event['state'] for event in run['events']] == [
        'created', 'retrieving', 'assessing', 'coding', 'validating_patch', 'testing', 'completed']
    assert run['intervention']['available_actions'] == []
    assert client.get(BASE).json()[0]['id'] == run['id']
    url = f'{BASE}/{run["id"]}'
    assert client.get(url + '/sections/testing').json()['status'] == 'passed'
    assert client.get(url + '/artifacts/patch').content == run['result']['testing']['final_patch'].encode()
    assert client.get(url + '/artifacts/report').json()['snapshot'] == FIXED['snapshot_id']


def test_planned_fixture_reports_real_event_sequence_and_no_p5_download(configured):
    client, service, _ = configured
    created = launch(client, {'template': 'editorial', 'plan': True})
    flush(service)
    run = detail(client, created)
    assert run['metrics']['planner_invocations'] == 1
    assert run['result']['planner']['valid'] is True
    assert 'reviewing' in [e['state'] for e in run['events']]
    assert run['state'] == 'awaiting_human'
    assert client.get(f'{BASE}/{run["id"]}/artifacts/patch').status_code == 409


def test_missing_archives_are_reported_and_cannot_be_replayed(configured):
    client, _, _ = configured
    options = client.get(BASE + '/options').json()
    for item in options['demos']:
        case = item['id']
        assert not item['available'] and item['missing'] and not item['modified']
        assert archive_availability(case)['available'] is False
        response = client.post(f'{BASE}/demos/{case}', headers=HEADERS, json={})
        assert response.status_code == 409


def test_clarification_reassesses_once_and_keeps_original_record(configured):
    client, service, _ = configured
    created = launch(client, {'text': 'Improve the documentation'})
    flush(service)
    run = detail(client, created)
    assert run['state'] == 'awaiting_human'
    url = f'{BASE}/{run["id"]}/resume'
    body = {'revision': run['revision'], 'action': 'clarify', 'template': 'editorial', 'notes': 'Only fix the cert_verify article.'}
    assert client.post(url, headers=HEADERS, json=body).status_code == 202
    assert client.post(url, headers=HEADERS, json=body).status_code == 409
    flush(service)
    current = detail(client, run)
    assert current['state'] == 'completed'
    assert current['input']['previous_input']['text'].endswith('Improve the documentation')
    assert current['input']['resolutions'][0]['source'] == 'local workspace operator'


def test_human_cannot_override_known_policy_violation(configured):
    client, service, _ = configured
    created = launch(client, {'text': 'Modify redirect downgrade behavior'})
    flush(service)
    run = detail(client, created)
    assert run['intervention']['available_actions'] == ['cancel']
    url = f'{BASE}/{run["id"]}'
    body = {'action': 'authorize', 'notes': 'Approve all', 'revision': run['revision']}
    assert client.post(url + '/resume', headers=HEADERS, json=body).status_code == 422
    body.update(action='clarify', template='ascii')
    assert client.post(url + '/resume', headers=HEADERS, json=body).status_code == 409
    cancelled = client.post(url + '/cancel', headers=HEADERS, json={'revision': run['revision']})
    assert cancelled.status_code == 200 and cancelled.json()['state'] == 'cancelled'


def test_resume_and_patch_download_reject_stale_snapshot(configured):
    client, service, snapshot = configured
    blocked = launch(client, {'text': 'Update documentation'})
    passed = launch(client, {'template': 'editorial'})
    flush(service)
    run = detail(client, blocked)
    snapshot.metadata['snapshot_id'] = 'source-2'
    assert client.get(f'{BASE}/{passed["id"]}/artifacts/patch').status_code == 409
    response = client.post(f'{BASE}/{run["id"]}/resume', headers=HEADERS,
                           json={'revision': run['revision'], 'action': 'clarify', 'template': 'editorial', 'notes': 'Limit scope.'})
    assert response.status_code == 409


def test_idempotency_and_invalid_state_transitions(configured):
    client, service, _ = configured
    key = str(uuid4())
    run = launch(client, {'template': 'editorial', 'submission_id': key})
    again = launch(client, {'template': 'editorial', 'submission_id': key})
    assert again['id'] == run['id']
    launch(client, {'template': 'ascii', 'submission_id': key}, 409)
    flush(service)
    assert [e['state'] for e in detail(client, run)['events']].count('coding') == 1
    with pytest.raises(Conflict):
        service.store.progress(run['id'], 'coding', 'Invalid transition.')


def test_interrupted_runs_are_not_restarted(tmp_path):
    path = tmp_path / 'interrupted.sqlite'
    first = RunStore(path)
    run = first.create('live', 'unfinished', {}, 'snapshot')
    first.claim(run['id'])
    recovered = RunStore(path)
    assert recovered.get(run['id'])['state'] == 'interrupted'
    assert recovered.claim(run['id']) is None


def test_archive_and_database_corruption_rejected(configured, monkeypatch):
    client, service, _ = configured
    run = launch(client, {'template': 'editorial'})
    flush(service)
    run_id = run['id']
    with service.store.transaction() as db:
        db.execute('UPDATE runs SET result = ? WHERE id = ?', (json.dumps({'testing': 'tampered'}), run_id))
    assert client.get(f'{BASE}/{run_id}/artifacts/patch').status_code == 409
    monkeypatch.setitem(ARCHIVES, 'P5_CASE_B_OUTPUT.json', '0' * 64)
    assert client.post(f'{BASE}/demos/B', headers=HEADERS, json={}).status_code == 409


def test_archive_hash_gate_with_separate_synthetic_bytes(tmp_path, monkeypatch):
    name = 'P5_CASE_B_OUTPUT.json'
    raw = b'{"synthetic_fixture": true}\n'
    (tmp_path / name).write_bytes(raw)
    monkeypatch.setattr(engine, 'ROOT', tmp_path)
    monkeypatch.setitem(ARCHIVES, name, digest(raw))
    origins = {}
    assert archive(name, origins) == {'synthetic_fixture': True}
    assert origins[name] == digest(raw)
    (tmp_path / name).write_bytes(b'{"synthetic_fixture": false}\n')
    with pytest.raises(WorkspaceError, match='SHA-256'):
        archive(name, {})


def test_local_access_validation_and_secret_redaction(configured, monkeypatch):
    client, _, _ = configured
    assert client.post(BASE, json={'text': 'Try'}).status_code == 403
    assert client.post(BASE, headers={**HEADERS, 'origin': 'https://other.invalid'}, json={'text': 'Try'}).status_code == 403
    assert client.get(BASE, headers={'host': 'outside.invalid'}).status_code == 403
    fake_secret = 'p6-test-credential-value'
    monkeypatch.setenv('CLOUDFLARE_API_TOKEN', fake_secret)
    error = client.post(BASE, json={'text': fake_secret}, headers=HEADERS)
    assert error.status_code == 422 and fake_secret not in error.text
    error = client.post(BASE, json={'authorized': fake_secret}, headers=HEADERS)
    assert error.status_code == 422 and fake_secret not in error.text


def test_approved_requests_inventory_and_path_traversal(configured):
    client, service, _ = configured
    service.workspace = Workspace
    index = client.get(BASE + '/workspace').json()
    assert index['name'] == 'requests' and index['consistent'] and not index['stale_files']
    assert index['chunk_count'] == 716
    path = 'src/requests/sessions.py'
    original = client.get(BASE + '/workspace/source', params={'path': path}).json()
    assert 'def resolve_redirects(' in original['source']
    assert any(item['name'].endswith('resolve_redirects') for item in original['symbols'])
    for forbidden in ('../../.env', 'src/requests/../../../.env', 'C:/Windows/win.ini', '.git/config'):
        assert client.get(BASE + '/workspace/source', params={'path': forbidden}).status_code == 404
    assert len(client.get(BASE + '/policies').json()) == 3
