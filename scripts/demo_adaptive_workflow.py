"""Show real evidence retrieval and simulated planning without executing changes."""

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.decision_engine import Blocker, TaskAssessment
from app.agents.knowledge_adapter import create_knowledge_agent
from app.agents.planner import ChangePlan
from app.api import create_repository_qa_service


CORPUS = Path('demo-corpus/adaptive')
POLICY = CORPUS / 'change-policy.md'
FAST_REQUEST = 'CHANGE_REQUEST: In HTTPAdapter.cert_verify, fix “Verify a SSL certificate” to “Verify an SSL certificate” in the docstring.'
PLANNED_REQUEST = ('CHANGE_REQUEST: Normalize ISO-8859-1 encoding aliases consistently between '
                   'get_encoding_from_headers and Response.text while preserving explicit encoding and fallback behavior.')
PLANNED_FILES = ['src/requests/utils.py', 'src/requests/models.py']


def editorial_assessment():
    return TaskAssessment(source='Demo author scoped assessment', scope='One article in the cert_verify docstring.',
                          target_files=['src/requests/adapters.py'], kind='editorial', dependencies='local',
                          test_scope='targeted', risk='low', policy_status='applicable', policy_source=str(POLICY),
                          policy_markers=['AP-1.'], policy_scope_reason='AP-1 covers scoped docstring edits.',
                          acceptance_criteria=['The article becomes “an”; technical meaning and executable behavior are unchanged.'],
                          required_checks=['Inspect a documentation-only diff.', 'Parse the edited file as Python.'])


def planned_assessment():
    return TaskAssessment(source='Demo author scoped assessment', scope='Coordinate header parsing with response text decoding.',
                          target_files=PLANNED_FILES, kind='feature', dependencies='cross_file', test_scope='integration',
                          risk='medium', policy_status='applicable', policy_source=str(POLICY), policy_markers=['AP-2.'],
                          policy_scope_reason='AP-2 covers the two participating decoding components.',
                          acceptance_criteria=['Alias matching is consistent and explicit encoding and fallback behavior are preserved.'],
                          required_checks=['Check header helper and Response.text with local, deterministic response fixtures.'])


class FixtureModel:
    """Exercise the real Planner and validator with explicit mock completions."""

    def __init__(self, uncertain=False):
        self.uncertain = uncertain
        self.review_count = 0

    def with_structured_output(self, schema):
        def invoke(prompt):
            if schema is ChangePlan:
                key = 'Exact evidence pointers: '
                pointers = ast.literal_eval(prompt.split(key, 1)[1].splitlines()[0])
                ids = [value['id'] for value in ast.literal_eval(prompt.split('\nConstraints: ', 1)[1].splitlines()[0])]
                return {'task_summary': 'Coordinate encoding alias handling', 'affected_files': [
                    {'path': path, 'action': 'modify', 'reason': 'Coordinate encoding alias handling.',
                     'evidence': [next(p for p in pointers if p.startswith(f'{path}:L'))]}
                    for path in PLANNED_FILES], 'steps': [
                    {'id': 'S1', 'description': 'Normalize alias parsing and retain the current fallback.',
                     'files': PLANNED_FILES, 'constraint_ids': ids,
                     'acceptance_criteria': 'Equivalent aliases decode identically and explicit encoding still takes precedence.'}],
                    'tests': {'new_to_add': ['Local fixtures for header aliases, explicit encoding and absent encoding.']}}
            self.review_count += 1
            rules = json.loads(prompt.split('Original constraints and sources: ', 1)[1].splitlines()[0])
            revise = self.uncertain and self.review_count == 1
            status = 'unmet' if revise else 'uncertain' if self.uncertain else 'met'
            return {'verdict': 'revise' if revise else 'uncertain' if self.uncertain else 'pass', 'assessments': [
                {'constraint_id': rule['id'], 'verdict': status, 'assessment': 'Fixture review response.',
                 'step_ids': ['S1'], 'evidence': [rule['source']]} for rule in rules],
                'contradictions': [], 'missing_requirements': [], 'blocking_issues': [],
                'revision_feedback': ['Pin decoding fallback behavior to current fixtures.'] if revise else [],
                'unresolved_questions': ['The fixture cannot establish correctness.'] if status == 'uncertain' else []}
        return type('FixtureGenerator', (), {'invoke': staticmethod(invoke)})()


def main():
    service = create_repository_qa_service(knowledge_agent=create_knowledge_agent(CORPUS))
    orchestrator = service.orchestrator

    def run_case(name, request, assessment, hints, *, model=None, **kwargs):
        orchestrator.planner_model = model
        result = orchestrator.run(request, adaptive=assessment, repository_hints=hints, **kwargs)['result']
        decision = result['decision']
        plan = result['planner'] or {}
        handoff = result['handoff'] or {}
        recorded = ((result['escalation'] or {}).get('previous_agent_outputs') or {}).get('recorded') or {}
        print(json.dumps({'case': name, 'initial_path': result['initial_execution_path'],
                          'path': decision['execution_path'], 'status': decision['workflow_status'],
                          'planner_invoked': result['planner'] is not None, 'generations': plan.get('attempts', 0),
                          'reviews': plan.get('review_calls', 0), 'structural_valid': plan.get('valid'),
                          'semantic_verdict': plan.get('semantic_review_verdict'),
                          'recorded_semantic_verdict': recorded.get('semantic_review_verdict'),
                          'retrievals': sum(row['stage'] == 'retrieval' for row in result['attempt_history']),
                          'evidence': result['grounding']['repository_evidence'],
                          'policy_sources': sorted({Path(p['source']).relative_to(ROOT).as_posix()
                                                   for p in result['grounding']['policy_evidence']}),
                          'handoff': handoff.get('kind'), 'ready_for_coding': result['ready_for_coding'],
                          'scope': handoff.get('allowed_target_files'), 'acceptance_criteria': handoff.get('acceptance_criteria'),
                          'model_responses': 'simulated' if model else 'none',
                          'human_decision_status': result['human_decision_status'], 'reasons': decision['decision_reasons']},
                         ensure_ascii=True))
        return result

    a = run_case('A', FAST_REQUEST, editorial_assessment(), 'HTTPAdapter cert_verify')
    b = run_case('B', PLANNED_REQUEST, planned_assessment(), 'get_encoding_from_headers Response text', model=FixtureModel())
    saved = json.loads(Path('P3_REVIEWED_LIVE_OUTPUT.json').read_text(encoding='utf-8'))
    redirect = saved['result']
    assert redirect['semantic_review_verdict'] == 'uncertain'
    finding = Blocker(code='known_policy_violation', detail='Recorded human review found the proposed downgrade remains sendable through _next.',
                      source='P3_SEMANTIC_REVIEW_REPORT.md')
    redirects = TaskAssessment(source='Recorded redirect review', scope='Block forbidden downgrade redirects.',
                               target_files=['src/requests/sessions.py', 'tests/test_requests.py'],
                               acceptance_criteria=['No forbidden transport dispatch or sendable next request.'],
                               required_checks=['Use local instrumented transport.'], kind='feature', dependencies='cross_file',
                               test_scope='integration', risk='high', risk_factors=['security'], policy_status='applicable',
                               policy_source='demo-corpus/redirect/redirect-security-policy.md', policy_markers=['RS-1.', 'RS-2.', 'RS-3.'],
                               policy_scope_reason='The recorded task falls under redirect security policy.')
    orchestrator.knowledge_agent = create_knowledge_agent('demo-corpus/redirect')
    c = run_case('C', saved['query'], redirects, 'Session resolve_redirects test_auth_is_stripped_on_http_downgrade',
                 known_blockers=[finding], previous_outputs=redirect)
    orchestrator.knowledge_agent = create_knowledge_agent(CORPUS)
    absent = editorial_assessment().model_copy(update={'target_files': ['src/requests/missing.py']})
    d = run_case('D', 'CHANGE_REQUEST: Fix the docstring in missing.py.', absent, 'missing.py')
    e = run_case('E', PLANNED_REQUEST, planned_assessment(), 'get_encoding_from_headers Response text', model=FixtureModel(uncertain=True))
    assert a['ready_for_coding'] and b['ready_for_coding']
    assert all(row['escalation'] and not row['ready_for_coding'] for row in (c, d, e))
    assert e['planner']['attempts'] == e['planner']['review_calls'] == 2


if __name__ == '__main__':
    main()
