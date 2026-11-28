import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.workflows.api import Workflows
from app.workflows.engine import ARCHIVES, replay
from app.workflows.store import Conflict, RunStore
from app.workflows.workspace import Workspace


BASE = '/api/v1/workflows'
HEADERS = {'X-Workflow-Client': 'local'}
FIXED = {'consistent': True, 'stale_files': [], 'snapshot_id': 'source-1'}


class Snapshot:
    def __init__(self):
        self.metadata = FIXED.copy()

    def snapshot(self):
        return self.metadata.copy()


def worker(request, emit):
    """Already tested P4/P5 output as a fixture, with explicit stage boundaries."""
    emit('assessing', 'Completed repository and policy retrieval.')
    if request['template']:
        if request['plan']:
            emit('planning', 'Planner started.')
            emit('reviewing', 'Semantic review.')
            emit('planning', 'Planner finished.')
            emit('coding', 'Coding started.')
            emit('validating_patch', 'Patch checked.')
            return replay('C')
        emit('coding', 'Fast specification used.')
        emit('validating_patch', 'Patch checked.')
        emit('testing', 'Trusted checks finished.')
        return replay('A')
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


def test_replays_preserve_archived_provenance_and_cannot_resume(configured):
    client, _, _ = configured
    expected = dict(A='completed', B='completed', C='incomplete', D='awaiting_human', E='completed', F='awaiting_human')
    for case, state in expected.items():
        response = client.post(f'{BASE}/demos/{case}', headers=HEADERS, json={})
        assert response.status_code == 201
        run = response.json()
        assert run['mode'] == 'replay' and run['state'] == state
        assert run['result']['archive'] and len(run['events']) == 2
        assert not run['intervention']['available_actions']
        if case == 'E':
            assert run['metrics']['repair_cycles'] == 1 and run['result']['original_execution'].startswith('Simulated')
        if case == 'D':
            assert run['metrics']['planner_invocations'] == 0 and not run['result'].get('coding')
        if case == 'F':
            assert run['result']['testing']['failure_category'] == 'test_timeout'
        assert client.post(f'{BASE}/{run["id"]}/resume',
                           json={'action': 'retry', 'notes': 'Try again.', 'revision': run['revision']},
                           headers=HEADERS).status_code == 409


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
    response = client.post(f'{BASE}/demos/B', headers=HEADERS, json={})
    run_id = response.json()['id']
    with service.store.transaction() as db:
        db.execute('UPDATE runs SET result = ? WHERE id = ?', (json.dumps({'testing': 'tampered'}), run_id))
    assert client.get(f'{BASE}/{run_id}/artifacts/patch').status_code == 409
    monkeypatch.setitem(ARCHIVES, 'P5_CASE_B_OUTPUT.json', '0' * 64)
    assert client.post(f'{BASE}/demos/B', headers=HEADERS, json={}).status_code == 409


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
