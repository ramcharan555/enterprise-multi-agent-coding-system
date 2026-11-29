"""Local workflow routes served beside the existing repository Q&A contract."""

import json
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from time import perf_counter
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.agents.adaptive_workflow import HumanResolution
from app.agents.workspace import WorkspaceError
from app.llm.cloudflare import redact_cloudflare_secrets
from app.llm.config import load_local_environment
from app.workflows.engine import DEMOS, archive_availability, execute, measurements, replay, safe_result, template_data, verified_patch
from app.workflows.store import ACTIVE, Conflict, RunStore
from app.workflows.workspace import ROOT, REPOSITORIES, Workspace, policy_documents


Template = Literal['editorial', 'ascii']
Case = Literal['A', 'B', 'C', 'D', 'E', 'F']
Section = Literal['decision', 'evidence', 'constraints', 'plan', 'patch', 'testing', 'escalation', 'metrics']


class CreateRun(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    text: Annotated[str, Field(max_length=4000)] = ''
    template: Template | None = None
    repository: Literal['requests', 'click'] = 'requests'
    plan: bool = False
    submission_id: UUID | None = None


class Revision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: Annotated[int, Field(ge=0)]


class Resume(Revision):
    action: Literal['clarify', 'retry']
    notes: Annotated[str, Field(min_length=1, max_length=2000)]
    template: Template | None = None


def local_only(request: Request):
    host = (request.headers.get('host') or '').lower()
    if not request.client or request.client.host not in ('127.0.0.1', '::1') or not (
            host.split(':')[0] in ('127.0.0.1', 'localhost') or host == '[::1]' or host.startswith('[::1]:')):
        raise HTTPException(403, 'The workflow workspace is available only on loopback.')
    if request.method not in ('GET', 'HEAD'):
        try:
            origin = urlsplit(request.headers.get('origin', ''))
        except ValueError:
            raise HTTPException(403, 'Invalid workflow request origin.') from None
        if (request.headers.get('x-workflow-client') != 'local' or
                (origin.netloc and (origin.scheme not in ('http', 'https') or origin.netloc.lower() != host)) or
                (request.headers.get('origin') and not origin.netloc) or
                request.headers.get('sec-fetch-site') in ('cross-site', 'same-site')):
            raise HTTPException(403, 'Workflow writes require the local same-origin client.')


def _clean(text):
    load_local_environment()
    clean = redact_cloudflare_secrets(text).strip()
    if clean != text.strip():
        raise HTTPException(422, 'Remove credentials from the submitted text.')
    return clean


def _request(body):
    text = _clean(body.text)
    if body.template:
        if body.repository != 'requests':
            raise HTTPException(422, 'Archived Requests profiles cannot run against Click.')
        _, canonical, *_ = template_data()[body.template]
        if text and text != canonical:
            raise HTTPException(422, 'The verified profile requires its exact assessed request. Clear the profile for custom intake.')
        text = canonical
    elif not text:
        raise HTTPException(422, 'Enter a change request.')
    if not text.upper().startswith('CHANGE_REQUEST:'):
        text = f'CHANGE_REQUEST: {text}'
    return {'text': text, 'template': body.template, 'plan': body.plan, 'repository': body.repository}


def _state(result):
    testing = result.get('testing') or {}
    if testing.get('status') == 'passed':
        verified_patch(result)
        return 'completed', 'The exact patch and original snapshot passed the configured P5 checks.'
    if result.get('escalation') or result.get('coding_escalation') or testing.get('human_escalation_required'):
        return 'awaiting_human', 'Verification or adaptive assessment requires human review.'
    return 'incomplete', 'There is no verified end-to-end completion.'


def intervention(record):
    result = record.get('result') or {}
    testing = result.get('testing') or {}
    escalation = result.get('escalation') or result.get('coding_escalation')
    if not escalation and testing.get('human_escalation_required'):
        escalation = {'stage': 'testing', 'reason': testing.get('failure_category'),
                      'blocking_issues': testing.get('blocking_issues', []),
                      'suggested_resolution': 'Review the verification evidence and the trusted execution profile.'}
    actions = []
    if record['mode'] == 'live' and record['state'] == 'awaiting_human':
        actions = ['cancel']
        body = record['input']
        decision = result.get('decision') or {}
        sensitive = {'known_policy_violation', 'policy_conflict', 'authorization_required'}
        if not body.get('resolutions') and not any(issue['code'] in sensitive for issue in decision.get('blocking_issues', [])):
            if not body['template'] and escalation and escalation['stage'] == 'assessment':
                actions.append('clarify')
            if (result.get('coding_escalation') or {}).get('reason') == 'check_provider':
                actions.append('retry')
    return {**(escalation or {}), 'available_actions': actions}


class Workflows:
    def __init__(self, path, runner=execute, workspace=Workspace):
        self.store = RunStore(path)
        self.runner = runner
        self.workspace = workspace
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='workflow')

    def workspace_for(self, repository):
        if repository == 'requests':
            return self.workspace()
        if self.workspace is not Workspace:
            raise WorkspaceError('The configured workspace has no Click repository.')
        return self.workspace(repository)

    def run(self, run_id):
        record = self.store.claim(run_id)
        if record is None:
            return
        started = perf_counter()
        result = None
        try:
            repository = record['input'].get('repository', 'requests')
            before = self.workspace_for(repository).snapshot()
            if before['snapshot_id'] != record['snapshot'] or not before['consistent'] or before['stale_files']:
                raise WorkspaceError('The Requests index, policy or source snapshot is stale. Start a new run after reassessment.')
            def progress(state, message):
                self.store.progress(run_id, state, redact_cloudflare_secrets(message))
            result = safe_result(self.runner({**record['input'], 'snapshot_id': record['snapshot']}, progress))
            if self.workspace_for(repository).snapshot() != before:
                raise WorkspaceError('The source, index or policy changed while verification was running.')
            state, message = _state(result)
        except (WorkspaceError, ValidationError):
            result = {'escalation': {'stage': 'verification', 'blocking_issues': [
                'Workflow provenance or snapshot could not be verified. Reassess the current workspace and start a new run.']}}
            state, message = 'incomplete', 'Completion refused by the provenance gate.'
        except Exception as exc:
            state, message = 'failed', f'Workflow execution failed ({type(exc).__name__}).'
        self.store.progress(run_id, state, message, result=result, elapsed=round((perf_counter() - started) * 1000, 1))

    def detail(self, run_id):
        record = self.store.get(str(run_id))
        result = record['result'] or {}
        record['intervention'] = intervention(record)
        record['metrics'] = measurements(result) if result else None
        testing = result.get('testing') or {}
        if testing.get('failure_category') == 'unsupported_isolation':
            record['isolation'] = 'No approved execution backend for this scope. A proposed patch is available for review.'
        elif (testing.get('baseline') or {}).get('environment', {}).get('backend') == 'docker':
            record['isolation'] = 'Restricted Docker profile for the registered repository and reviewed test snapshot.'
        else:
            record['isolation'] = 'Only reviewed execution profiles can run the current source and tests.'
        return record

    def resume(self, run_id, body):
        notes = _clean(body.notes)
        if not notes:
            raise HTTPException(422, 'Explain the clarification or retry.')
        with self.store.transaction() as db:
            row = self.store.row(db, run_id)
            current = self.store.encode(row)
            snapshot = self.workspace_for(current['input'].get('repository', 'requests')).snapshot()
            if row['revision'] != body.revision or body.action not in intervention(current)['available_actions']:
                raise Conflict('The resume action is stale or unavailable for this blocker.')
            if not snapshot['consistent'] or snapshot['stale_files'] or snapshot['snapshot_id'] != row['snapshot']:
                raise Conflict('The workspace changed. Create a fresh workflow against the current snapshot.')
            supplied = current['input']
            if body.action == 'clarify':
                if not body.template:
                    raise HTTPException(422, 'Select the exact replacement request to reassess.')
                supplied = _request(CreateRun(template=body.template, plan=supplied['plan'],
                                              repository=supplied.get('repository', 'requests')))
            elif body.template:
                raise HTTPException(422, 'Retry uses the same assessed request and scope.')
            resolution = HumanResolution(source='local workspace operator', notes=notes, action=body.action)
            supplied.update(resolutions=[resolution.model_dump()], previous_input=current['input'],
                            previous_result=current['result'])
            self.store.advance(db, row, 'created', 'Recorded human input. Queued a fresh adaptive assessment.', body=supplied)
            db.execute('UPDATE runs SET result=NULL,result_hash=NULL,duration_ms=NULL WHERE id=?', (run_id,))
        self.pool.submit(self.run, run_id)


class WorkflowRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def guarded(request):
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(422, 'The workflow request does not match the API schema.') from None
            except KeyError:
                raise HTTPException(404, 'Workflow record is unavailable.') from None
            except (WorkspaceError, Conflict, ValidationError) as exc:
                detail = str(exc) if isinstance(exc, (WorkspaceError, Conflict)) else 'Invalid workflow artifact.'
                raise HTTPException(409, redact_cloudflare_secrets(detail)) from None
            except OSError:
                raise HTTPException(503, 'An approved workspace file is unavailable.') from None

        return guarded


class WorkflowRoutes(APIRouter):
    def __init__(self, services):
        from fastapi import Depends

        super().__init__(prefix='/api/v1/workflows', dependencies=[Depends(local_only)], route_class=WorkflowRoute)
        self.services = services

    def service(self):
        return self.services()


def create_router(services=None):
    @lru_cache(maxsize=1)
    def default_service():
        return Workflows(ROOT / '.workspace' / 'runs.sqlite3')

    router = WorkflowRoutes(services or default_service)

    @router.get('/workspace')
    def workspace(repository: Literal['requests', 'click'] = 'requests'):
        return router.service().workspace_for(repository).describe()

    @router.get('/workspace/source')
    def source(path: Annotated[str, Query(max_length=180)],
               repository: Literal['requests', 'click'] = 'requests'):
        try:
            item = router.service().workspace_for(repository).preview(path)
            load_local_environment()
            item['source'] = redact_cloudflare_secrets(item['source'])
            return item
        except (OSError, WorkspaceError):
            raise HTTPException(404, 'File is outside the approved preview inventory.') from None

    @router.get('/policies')
    def policies():
        load_local_environment()
        return json.loads(redact_cloudflare_secrets(json.dumps(policy_documents(), ensure_ascii=False)))

    @router.get('/options')
    def options():
        return {'demos': [{'id': key, 'title': row[0], 'provenance': row[1],
                           **archive_availability(key)} for key, row in DEMOS.items()],
                'templates': [{'id': key, 'title': row[0], 'text': row[1]} for key, row in template_data().items()],
                'repositories': list(REPOSITORIES)}

    @router.get('')
    def history():
        return router.service().store.list()

    @router.post('', status_code=202)
    def create(body: CreateRun):
        service = router.service()
        requested = _request(body)
        snapshot = service.workspace_for(requested['repository']).snapshot()
        record = service.store.create('live', requested['text'], requested, snapshot['snapshot_id'],
                                      str(body.submission_id) if body.submission_id else None)
        if record['state'] == 'created':
            service.pool.submit(service.run, record['id'])
        return service.detail(record['id'])

    @router.post('/demos/{case}', status_code=201)
    def demo(case: Case):
        service = router.service()
        try:
            result = safe_result(replay(case))
            state, message = _state(result)
            if case == 'C':
                state = 'incomplete'
        except (OSError, WorkspaceError, ValidationError):
            raise HTTPException(409, 'The pinned demo is unavailable, was modified, or its source is stale.') from None
        snapshot = service.workspace_for('requests').snapshot()
        if not snapshot['consistent'] or snapshot['stale_files']:
            raise HTTPException(409, 'The repository index is stale or inconsistent.')
        record = service.store.create('replay', DEMOS[case][0], {'case': case}, snapshot['snapshot_id'])
        service.store.progress(record['id'], state, f'Archive loaded. {message}', result=result)
        return service.detail(record['id'])

    @router.get('/{run_id}')
    def detail(run_id: UUID):
        return router.service().detail(run_id)

    @router.get('/{run_id}/events')
    def events(run_id: UUID):
        return router.service().detail(run_id)['events']

    @router.get('/{run_id}/sections/{section}')
    def section(run_id: UUID, section: Section):
        run = router.service().detail(run_id)
        result = run['result'] or {}
        grounding = result.get('grounding') or (result.get('handoff') or {}).get('grounding') or {}
        return {
            'decision': result.get('decision'), 'evidence': grounding,
            'constraints': grounding.get('policy_evidence'), 'plan': result.get('planner'),
            'patch': {'coding': result.get('coding'), 'final': (result.get('testing') or {}).get('final_patch')},
            'testing': result.get('testing'), 'escalation': run['intervention'], 'metrics': run['metrics'],
        }[section]

    @router.post('/{run_id}/resume', status_code=202)
    def resume(run_id: UUID, body: Resume):
        service = router.service()
        service.resume(str(run_id), body)
        return service.detail(run_id)

    @router.post('/{run_id}/cancel')
    def cancel(run_id: UUID, body: Revision):
        service = router.service()
        with service.store.transaction() as db:
            row = service.store.row(db, str(run_id))
            if row['mode'] != 'live' or row['revision'] != body.revision or row['state'] not in ('created', 'awaiting_human'):
                raise Conflict('Only a queued or waiting live run can be cancelled.')
            service.store.advance(db, row, 'cancelled', 'Cancelled by the local operator.')
        return service.detail(run_id)

    @router.get('/{run_id}/artifacts/{kind}')
    def download(run_id: UUID, kind: Literal['patch', 'report']):
        service = router.service()
        record = service.detail(run_id)
        if record['state'] in ACTIVE:
            raise Conflict('Wait for a terminal result before exporting artifacts.')
        if kind == 'patch':
            if (record['state'] != 'completed'
                    or service.workspace_for(record['input'].get('repository', 'requests')).snapshot()['snapshot_id'] != record['snapshot']):
                raise Conflict('The verified patch is unavailable for this run or snapshot.')
            content, media, extension = verified_patch(record['result']), 'text/plain', 'patch'
        else:
            content, media, extension = json.dumps(record, indent=2, ensure_ascii=False), 'application/json', 'json'
        return Response(content, media_type=media, headers={
            'Content-Disposition': f'attachment; filename="workflow-{run_id}.{extension}"',
            'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
        })

    return router
