"""Production workflow adapter and explicitly labeled archive playback."""

import json
import os
import re
from functools import lru_cache

from app.agents.coding_agent import CodingAgent
from app.agents.assessment import assess_request
from app.agents.decision_engine import Blocker
from app.agents.knowledge_adapter import create_knowledge_agent
from app.agents.planner import get_code_context
from app.agents.policy_retrieval import BGEEncoder, PolicyIndex, load_rules
from app.agents.test_runner import UnsupportedTestRunner
from app.agents.docker_runner import DockerTestRunner
from verification.docker_profile import DockerProfile
from app.agents.testing_agent import TestingAgent, TestingResult
from app.agents.workspace import WorkspaceError, capture, digest
from app.llm.cloudflare import CloudflareChat, CloudflareError, redact_cloudflare_secrets
from app.llm.config import DEFAULT_CLOUDFLARE_MODEL, configured_model, load_local_environment
from app.workflows.workspace import POLICIES, ROOT, VENDOR, canonical_hash, read_source, repository_config
from verification.requests_profile import RequestsProfile


ARCHIVES = {
    'P4_FAST_PATH_OUTPUT.json': '309579c79e8d6cf19e0cecfff167e4d000f5cab75f05f375bcaf3eb217461292',
    'P4_PLANNED_PATH_OUTPUT.json': '880132340ee2e5f79efa93eab7b7946f6e20422eb6a8d264c3ce764bc218f228',
    'P3_REVIEWED_LIVE_OUTPUT.json': 'ce6a7cc6f03504df7b437b3070c287a4a2f5564a5897b8f3117ede6f9e4baba2',
    'P5_CASE_A_OUTPUT.json': 'd7e112b30d3a3e75da78d81272e953d4c79c776312a5a15344724f594c013753',
    'P5_CASE_B_OUTPUT.json': '5d5924e60a0645d2d3184528e0f566c4a044977980f4496ac37a98ae7f794538',
    'P5_CASE_C_OUTPUT.json': '08c7a2c7015d13f6191d7b2ff77fcbb936cd7c9e835ff07fc7a705156fef72be',
    'P5_CASE_E_OUTPUT.json': 'f47db0ee3fb98cc0bee0f403080294672cc68f19c0bc5908887dd82985187616',
    'P5_CASE_F_OUTPUT.json': 'db9906f52c5870ad5149518a2d40b18f4c9ff51a9ff8d4fa7b572e33f2015f2a',
}
ARCHIVE_CASE_FILES = {
    'A': ('P5_CASE_A_OUTPUT.json', 'P4_FAST_PATH_OUTPUT.json'),
    'B': ('P5_CASE_B_OUTPUT.json',),
    'C': ('P4_PLANNED_PATH_OUTPUT.json',),
    'D': ('P3_REVIEWED_LIVE_OUTPUT.json', 'P5_CASE_E_OUTPUT.json'),
    'E': ('P5_CASE_C_OUTPUT.json',),
    'F': ('P5_CASE_F_OUTPUT.json', 'P4_FAST_PATH_OUTPUT.json'),
}


def archive_availability(case):
    """Report integrity without fabricating or loading a historical result."""
    missing, modified = [], []
    for name in ARCHIVE_CASE_FILES[case]:
        try:
            raw = read_source(ROOT, name, 2_000_000)
        except (OSError, WorkspaceError):
            missing.append(name)
            continue
        if digest(raw) != ARCHIVES[name]:
            modified.append(name)
    return {'available': not missing and not modified, 'missing': missing, 'modified': modified}
OPEN_REQUEST_INDEX = ROOT / 'data/requests-v2'
DEMOS = {
    'A': ('Localized docstring change', 'Live generation and real pytest'),
    'B': ('Behavioral acceptance', 'Live Gemma 4 and real pytest'),
    'C': ('Conditional planning', 'Simulated planning, review, and coding'),
    'D': ('Policy escalation', 'Archived live review and blocked adaptive run'),
    'E': ('Regression and repair', 'Simulated coding and repair, real pytest'),
    'F': ('Execution safety', 'Rejected unsafe inputs and real pytest timeouts'),
}


def archive(name, origins):
    raw = read_source(ROOT, name, 2_000_000)
    if digest(raw) != ARCHIVES[name]:
        raise WorkspaceError('An experimental archive failed its pinned SHA-256 check.')
    origins[name] = ARCHIVES[name]
    return json.loads(raw)


def replay(case):
    origins = {}
    if case == 'D':
        review = archive('P3_REVIEWED_LIVE_OUTPUT.json', origins)
        testing = archive('P5_CASE_E_OUTPUT.json', origins)['testing']
        planner = review['result']
        return {
            'developer_request': review['query'], 'archive': origins, 'planner': planner,
            'historical_planner_only': True, 'testing': testing,
            'grounding': {'repository_evidence': (planner.get('grounding') or {}).get('code_evidence', []),
                          'policy_evidence': (planner.get('grounding') or {}).get('constraints', [])},
            'decision': {'execution_path': 'human_assisted', 'human_intervention_required': True,
                         'blocking_issues': testing['blocking_issues']},
            'escalation': {'stage': 'assessment', 'blocking_issues': testing['blocking_issues'],
                           'suggested_resolution': 'Review the original redirect policy and the unresolved prepared next request contradiction.'},
        }
    if case == 'C':
        saved = archive('P4_PLANNED_PATH_OUTPUT.json', origins)
        return {**saved, 'developer_request': saved['coding']['developer_request'], 'archive': origins,
                'escalation': {'stage': 'testing', 'blocking_issues': ['No P5 execution was recorded for this planned patch.']}}
    p5_case = {'A': 'A', 'B': 'B', 'E': 'C', 'F': 'F'}[case]
    saved = archive(f'P5_CASE_{p5_case}_OUTPUT.json', origins)
    testing = saved['testing']
    if case in ('A', 'F'):
        base = archive('P4_FAST_PATH_OUTPUT.json', origins)
    else:
        coding = saved['details']['coding']
        base = {'coding': coding, 'decision': {'execution_path': saved['details']['path']},
                'grounding': {'repository_evidence': coding['repository_evidence'],
                              'policy_evidence': coding['enterprise_constraints']}}
    return {**base, 'developer_request': testing['request'], 'testing': testing, 'archive': origins,
            'archive_details': {k: v for k, v in saved['details'].items() if k != 'coding'},
            'original_execution': DEMOS[case][1]}


def template_data():
    from scripts.demo_adaptive_workflow import FAST_REQUEST, editorial_assessment
    from scripts.demo_testing_agent import BEHAVIOR_REQUEST, _behavior_task

    return {'editorial': ('Docstring article', FAST_REQUEST, editorial_assessment, 'AP', 'cert_verify', 'A'),
            'ascii': ('ASCII predicate guard', BEHAVIOR_REQUEST, _behavior_task, 'TP', 'unicode_is_ascii', 'B')}


@lru_cache(maxsize=3)
def _retrieval_service(policy, snapshot_id):
    from app.api import create_repository_qa_service

    source = ROOT / POLICIES[policy]
    return create_repository_qa_service(
        knowledge_agent=create_knowledge_agent(source.parent, source_files=[source.name]),
    )


@lru_cache(maxsize=4)
def _open_service(repository, snapshot_id, mode, index_digest):
    from app.api import create_repository_qa_service

    rules = []
    scopes = {'AP-1': ('editorial',), 'AP-2': ('decoding',), 'TP-1': ('ascii',),
              'RS-1': ('redirect',), 'RS-2': ('redirect',), 'RS-3': ('redirect',)}
    for path in POLICIES.values():
        rules.extend(load_rules(ROOT / path, authority=1, version=1, scopes=scopes))
    encoder = BGEEncoder(ROOT / '.workspace/models/hub') if mode != 'lexical' else None
    catalog = PolicyIndex(rules, mode=mode, encoder=encoder)
    config = repository_config(repository)
    return create_repository_qa_service(knowledge_agent=catalog, repository=config['root'],
                                        index_dir=config['index']), catalog


def _authorized_expansion(task, request_text, proposed, details, root=None):
    """Only developer-named existing paths can widen an open request automatically."""
    if (not proposed or len(proposed) > 3 or task.policy_status != 'applicable'
            or len(details) != len(proposed) or {item.get('path') for item in details} != set(proposed)):
        return None
    expanded = list(dict.fromkeys([*task.target_files, *proposed]))
    if len(expanded) > 3:
        return None
    try:
        for item in details:
            if (item.get('updated_risk') not in ('low', 'medium')
                    or not item.get('reason', '').strip() or not item.get('dependencies')
                    or not item.get('enterprise_constraints') or not item.get('repository_evidence')):
                return None
            if not all(re.fullmatch(re.escape(item['path']) + r':L[1-9][0-9]*-[1-9][0-9]*', pointer)
                       for pointer in item['repository_evidence']):
                return None
        for path in proposed:
            if path not in request_text:
                return None
            from app.agents.workspace import safe_file
            safe_file(root or VENDOR, path)
    except (OSError, WorkspaceError):
        return None
    return task.model_copy(update={
        'source': 'Explicit developer-named scope expansion with fresh repository verification',
        'target_files': expanded,
        'scope': task.scope + ' Authorized additional files: ' + ', '.join(proposed) + '.',
        'dependencies': 'cross_file',
        'risk': 'medium',
        'planning_requested': True,
    })


def execute(request, progress):
    load_local_environment()
    repository = request.get('repository', 'requests')
    config = repository_config(repository)
    source_root, index_root = config['root'], config['index']
    assessment = None
    index_provenance = None
    if request['template']:
        if repository != 'requests':
            raise WorkspaceError('Requests templates cannot run against Click.')
        _, _, assess, policy, hints, profile = template_data()[request['template']]
        task = assess().model_copy(update={'policy_source': str(ROOT / POLICIES[policy]),
                                          'planning_requested': request['plan']})
    else:
        from app.repository.versioned_index import verify as verify_index
        policy, hints, profile = 'RS' if re.search(r'redirect|downgrade', request['text'], re.I) else 'AP', '', None
    if profile:
        service = _retrieval_service(policy, request['snapshot_id'])
    else:
        mode = os.environ.get('WORKFLOW_POLICY_MODE', 'lexical')
        progress('retrieving', f'Gathering repository and {mode} policy evidence for open request assessment.')
        index_provenance = verify_index(source_root, index_root)
        service, catalog = _open_service(repository, request['snapshot_id'], mode, canonical_hash(index_provenance))
        code = get_code_context(request['text'], service.orchestrator.agents['location'].toolkit)
        task, assessment = assess_request(request['text'], code, catalog)
        if request['plan']:
            task = task.model_copy(update={'planning_requested': True})
    blockers = []
    if policy == 'RS':
        blockers.append(Blocker(code='known_policy_violation',
                                detail='The archived no-follow downgrade policy contradiction is unresolved.',
                                source=POLICIES['RS']))
    if configured_model() != f'cloudflare:{DEFAULT_CLOUDFLARE_MODEL}':
        blockers.append(Blocker(code='requirements', detail='Live workflow execution requires the configured Gemma 4 provider.'))
    model = None
    if not blockers and task.risk in ('low', 'medium'):
        try:
            model = CloudflareChat.from_environment(DEFAULT_CLOUDFLARE_MODEL)
        except CloudflareError:
            blockers.append(Blocker(code='requirements', detail='Live workflow provider configuration is unavailable.'))
        else:
            model.call_limit = min(10, max(1, int(os.environ.get('WORKFLOW_MODEL_CALL_BUDGET', '6'))))
    def make_tester(current):
        if profile:
            return TestingAgent(RequestsProfile(profile),
                                graph=service.context_builder.graph_expander)
        if assessment is None:
            return None
        runner = DockerTestRunner(timeout=90)
        if not runner.available():
            return None
        try:
            docker_profile = DockerProfile(repository, source_root, current.target_files,
                                            current.create_files,
                                            source_manifest='versioned' if repository == 'click' else 'docker')
        except WorkspaceError:
            return None
        return TestingAgent(docker_profile, runner=runner,
                            graph=service.context_builder.graph_expander,
                            proposal_model=model)

    active_tester = [None]

    def execute_assessed(current, prior=None):
        active_tester[0] = make_tester(current)
        return service.orchestrator.run(
            request['text'], adaptive=current, repository_hints=hints, known_blockers=blockers,
            coding_agent=CodingAgent(model=model, max_attempts=1),
            testing_agent=active_tester[0], progress=progress,
            resolution_history=request.get('resolutions', ()), workflow_model=model,
            previous_outputs=prior,
        )
    response = execute_assessed(task)
    if response['agent'] != 'adaptive':
        raise WorkspaceError('The request did not reach adaptive change routing.')
    result = response['result']
    if (assessment is not None and not task.planning_requested
            and (result.get('coding_escalation') or {}).get('reason') == 'reassess_for_planning'):
        previous = result
        progress('retrieving', 'Reassessing the unchanged authorized scope for one planned attempt.')
        result = execute_assessed(task.model_copy(update={'planning_requested': True}), prior=previous)['result']
        result['previous_attempt'] = previous
    if (assessment is not None and (result.get('coding_escalation') or {}).get('reason') == 'reassess_scope'):
        proposed = result['coding_escalation'].get('scope_expansion_requested') or []
        details = result['coding_escalation'].get('scope_expansion_details') or []
        expanded = _authorized_expansion(task, request['text'], proposed, details, source_root)
        if expanded is not None:
            previous = result
            progress('retrieving', 'Reassessing developer-named additional files with fresh evidence.')
            task = expanded
            result = execute_assessed(task, prior=previous)['result']
            result['previous_attempt'] = previous
            result['scope_expansion_decision'] = {'status': 'authorized_for_reassessment',
                                                  'paths': proposed, 'rationale': details}
        else:
            result['scope_expansion_decision'] = {'status': 'escalated', 'paths': proposed,
                                                  'reason': 'Trusted authorization or grounded expansion details were unavailable.'}
    if assessment is not None:
        if verify_index(source_root, index_root) != index_provenance:
            raise WorkspaceError('The open-request repository index changed during the workflow.')
        result['index_provenance'] = {k: index_provenance[k] for k in ('schema_version', 'snapshot_id', 'model_revision')}
        result['task_assessment'] = assessment
        if active_tester[0] is None and (result.get('coding') or {}).get('ready_for_p5'):
            unsupported = UnsupportedTestRunner().run({}, [])
            result['testing'] = TestingResult(status='incomplete', failure_category=unsupported.status,
                blocking_issues=[unsupported.stderr]).model_dump()
    if model is not None:
        result['workflow_model_budget'] = {'maximum_calls': model.call_limit, 'observed_calls': len(model.calls)}
    result['repository'] = repository
    return result


def safe_result(result):
    """Sanitize all persisted output and remove the internal authorization token."""
    load_local_environment()
    value = {k: v for k, v in result.items() if k != 'authorization_binding'}
    return json.loads(redact_cloudflare_secrets(json.dumps(value, ensure_ascii=False)))


def verified_patch(result):
    testing = TestingResult.model_validate(result.get('testing'))
    coding = result.get('coding') or {}
    if (testing.status != 'passed' or not testing.eligible_for_completion or not testing.final_patch
            or testing.human_escalation_required or result.get('escalation')
            or not coding.get('ready_for_p5') or not coding.get('scope_validation_passed')
            or testing.source_fingerprint != coding.get('source_fingerprint')
            or testing.handoff_fingerprint != coding.get('handoff_fingerprint')
            or not testing.patched_fingerprint or not testing.baseline or not testing.patched
            or testing.baseline['status'] != 'completed' or testing.patched['status'] != 'completed'
            or any(rule['status'] != 'verified_by_check' for rule in testing.policy_verification)):
        raise WorkspaceError('The run has no verified P5 completion artifact.')
    if (not testing.repair_history and (testing.patched_fingerprint != coding.get('patched_fingerprint')
            or testing.patch_sha256 != coding.get('patch_sha256'))):
        raise WorkspaceError('P4 and P5 patch provenance disagrees.')
    if testing.repair_history and testing.repair_history[-1].get('new_patch_sha256') != testing.patch_sha256:
        raise WorkspaceError('Final repair provenance disagrees with the P5 patch.')
    patch = testing.final_patch.encode('utf-8')
    if digest(patch) != testing.patch_sha256:
        raise WorkspaceError('The patch failed its SHA-256 check.')
    scoped = coding['source_files_sha256']
    if canonical_hash(scoped) != testing.source_fingerprint:
        raise WorkspaceError('The original source manifest failed its SHA-256 check.')
    capture(repository_config(result.get('repository', 'requests'))['root'], scoped)
    return patch


def measurements(result):
    planner, coding, testing = (result.get(k) or {} for k in ('planner', 'coding', 'testing'))
    calls = [*(planner.get('model_metadata') or {}).get('calls', []),
             *coding.get('provider_calls', []), *testing.get('provider_calls', [])]
    attempts = result.get('attempt_history')
    def total(key):
        observed = [call.get(key, (call.get('token_usage') or {}).get(key)) for call in calls]
        values = [value for value in observed if isinstance(value, (float, int))]
        return round(sum(values), 2) if values else None
    return {'model': coding.get('model') or (planner.get('model_metadata') or {}).get('model'),
            'provider': coding.get('provider') or (planner.get('model_metadata') or {}).get('provider'),
            'planner_invocations': int(bool(planner) and not result.get('historical_planner_only')),
            'plan_generations': planner.get('attempts') if planner else 0,
            'retrieval_attempts': sum(row.get('stage') == 'retrieval' for row in attempts) if attempts is not None else None,
            'semantic_reviews': planner.get('review_calls') if planner else 0,
            'coding_attempts': coding.get('attempts', 0), 'repair_cycles': len(testing.get('repair_history', [])),
            'proposal_calls': testing.get('model_call_counts', {}).get('test_generation', 0),
            'provider_calls': calls, 'input_tokens': total('input_tokens'), 'output_tokens': total('output_tokens'),
            'model_latency_ms': total('latency_ms'), 'structural_valid': planner.get('valid'),
            'semantic_verdict': planner.get('semantic_review_verdict')}
