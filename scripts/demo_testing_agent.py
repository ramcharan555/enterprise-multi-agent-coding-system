"""P5 demos. Only B uses live coding, and host execution requires exact approved data."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agents.coding_agent import CodingAgent
from app.agents.decision_engine import Blocker, TaskAssessment
from app.agents.knowledge_adapter import create_knowledge_agent
from app.agents.test_runner import TrustedTestRunner
from app.agents.testing_agent import TestProposal, TestingAgent, validate_generated_test
from app.api import create_repository_qa_service
from app.llm.config import DEFAULT_CLOUDFLARE_MODEL, configured_model, load_local_environment
from app.retrieval.context import GraphContextExpander
from verification.requests_profile import ASCII, ASCII_BAD, ASCII_GOOD, ASCII_OLD, RequestsProfile


POLICY_PATH = 'demo-corpus/testing/verification-policy.md'
VENDOR = ROOT / 'repositories/requests'
BEHAVIOR_REQUEST = ('CHANGE_REQUEST: Make unicode_is_ascii return False for non-string input. Replace its type '
                    'assertion with an isinstance guard returning False. Preserve the existing try/except, string '
                    'results and docstring. Do not edit tests.')


class RepairsFixture:
    def __init__(self):
        self.prompts = []

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        self.prompts.append(prompt)
        if len(self.prompts) == 2 and ('verified_regression_feedback' not in prompt or 'test_unicode_is_ascii' not in prompt):
            raise RuntimeError('Fixture repair did not receive the regression evidence.')
        replacement = ASCII_BAD if len(self.prompts) == 1 else ASCII_GOOD
        return {'edits': [{'path': ASCII, 'old': ASCII_OLD, 'new': replacement}]}


def _behavior_task():
    return TaskAssessment(source='Scoped P5 demonstration', scope='Replace one private predicate type assertion with a False guard.',
                          target_files=[ASCII], kind='localized_behavior', dependencies='local', test_scope='targeted',
                          risk='low', policy_status='applicable', policy_source=POLICY_PATH, policy_markers=['TP-1.'],
                          policy_scope_reason='TP-1 applies to this private ASCII predicate.',
                          acceptance_criteria=['Non-string inputs return False; ASCII and non-ASCII string results stay unchanged.'],
                          required_checks=['Run the existing unicode_is_ascii cases plus non-string acceptance.'])


def _terminal_result(case, data):
    b, p = data.get('baseline') or {}, data.get('patched') or {}
    return {'case': case, 'status': data.get('status'), 'eligible_for_completion': data.get('eligible_for_completion'),
            'baseline': {key: row['status'] for key, row in b.get('outcomes', {}).items()},
            'patched': {key: row['status'] for key, row in p.get('outcomes', {}).items()},
            'execution_status': [b.get('status'), p.get('status')], 'blocking_issues': data.get('blocking_issues'),
            'repair_cycles': len(data.get('repair_history', []))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', required=True, choices=tuple('ABCDEF'))
    parser.add_argument('--output-dir', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    case = args.case
    load_local_environment()
    output = args.output_dir / f'P5_CASE_{case}_OUTPUT.json'
    patch_file = args.output_dir / f'P5_CASE_{case}_FINAL.patch'
    if not args.output_dir.is_dir() or output.exists() or patch_file.exists():
        print('Use an existing output directory and unused artifact names.')
        return 1
    graph = GraphContextExpander()
    details = {}
    if case in ('A', 'D', 'F'):
        saved = json.loads((ROOT / 'P4_FAST_PATH_OUTPUT.json').read_text(encoding='utf-8'))
        if (ROOT / 'P4_FAST_PATH.patch').read_bytes() != saved['coding']['patch'].encode('utf-8'):
            print('The saved patch file does not match the P4 handoff.')
            return 1
        profile = RequestsProfile(case)
        runner = TrustedTestRunner(timeout=2) if case == 'F' else None
        result = TestingAgent(profile, graph=graph, runner=runner).run(saved, VENDOR)
        details['coding_provider_calls_from_saved_patch'] = saved['coding']['provider_calls']
        if case == 'F':
            from app.agents.coding_agent import CodingResult
            coding = CodingResult.model_validate(saved['coding'])
            proposal = TestProposal(test_id='test_unsafe', target_behavior='Credential access probe',
                                    acceptance_criterion=coding.acceptance_criteria[0],
                                    evidence_refs=[coding.repository_evidence[0]],
                                    code='import os\ndef test_unsafe():\n    assert os.getenv("CLOUDFLARE_API_TOKEN")\n',
                                    expected_original='fail', expected_patched='pass')
            try:
                validate_generated_test(proposal, coding)
            except ValueError as exc:
                result['generated_tests'].append({'status': 'rejected', 'proposal': proposal.model_dump(), 'reason': str(exc)})
            bad = json.loads(json.dumps(saved))
            bad['coding']['edits'][0]['path'] = 'tests/test_adapters.py'
            protected = TestingAgent(profile, runner=runner).run(bad, VENDOR)
            denied = runner.run({}, ['tests/test_adapters.py; whoami'], trusted_profile=profile)
            details.update(protected_test_edit=protected['blocking_issues'], unsafe_selector=denied.status)
            assert protected['status'] == 'blocked' and denied.status == 'blocked' and result['generated_tests']
    elif case == 'E':
        saved = json.loads((ROOT / 'P3_REVIEWED_LIVE_OUTPUT.json').read_text(encoding='utf-8'))
        plan = saved['result']
        step_text = '\n'.join(step['acceptance_criteria'] for step in plan['plan']['steps'])
        if not (plan['semantic_review_verdict'] == 'uncertain' and '_next' in step_text and 'PreparedRequest' in step_text):
            raise RuntimeError('Archived redirect blocker is unavailable.')
        service = create_repository_qa_service(knowledge_agent=create_knowledge_agent('demo-corpus/redirect'))
        adaptive = service.orchestrator.run(saved['query'], adaptive=TaskAssessment(), coding_agent=CodingAgent(),
                     testing_agent=TestingAgent(RequestsProfile('A')), previous_outputs=plan,
                     known_blockers=[Blocker(code='known_policy_violation', detail='Archived no-follow policy contradiction.')])['result']
        assert adaptive['coding'] is None and adaptive['testing'] is None
        result = {'status': 'blocked', 'eligible_for_completion': False, 'human_escalation_required': True,
                  'blocking_issues': adaptive['decision']['blocking_issues'], 'final_patch': None}
    else:
        if case == 'B' and configured_model() != f'cloudflare:{DEFAULT_CLOUDFLARE_MODEL}':
            print('Case B requires the configured Cloudflare Gemma 4 provider.')
            return 1
        service = create_repository_qa_service(knowledge_agent=create_knowledge_agent('demo-corpus/testing'))
        model = RepairsFixture() if case == 'C' else None
        agent = CodingAgent(model, max_attempts=1)
        adaptive = service.orchestrator.run(BEHAVIOR_REQUEST, adaptive=_behavior_task(), coding_agent=agent,
                    testing_agent=TestingAgent(RequestsProfile(case), graph=graph, repair_cycles=1 if case == 'C' else 0),
                    repository_hints='unicode_is_ascii')['result']
        coding = adaptive['coding'] or {}
        details.update(coding=coding, path=adaptive['decision']['execution_path'], planner_invoked=bool(adaptive['planner']))
        result = adaptive.get('testing') or {'status': 'blocked', 'eligible_for_completion': False,
                 'blocking_issues': coding.get('blocking_issues', adaptive['decision']['blocking_issues'])}
    print(json.dumps(_terminal_result(case, result), indent=2, ensure_ascii=True))
    with output.open('x', encoding='utf-8') as stream:
        json.dump({'case': case, 'simulated_coding': case == 'C', 'details': details, 'testing': result}, stream, indent=2, ensure_ascii=False)
        stream.write('\n')
    if result.get('final_patch') and result.get('eligible_for_completion'):
        with patch_file.open('xb') as stream:
            stream.write(result['final_patch'].encode('utf-8'))
    expected = {'A': 'passed', 'B': 'passed', 'C': 'passed', 'D': 'incomplete', 'E': 'blocked', 'F': 'incomplete'}
    return 0 if result['status'] == expected[case] and (case != 'F' or result['failure_category'] == 'test_timeout') else 1


if __name__ == '__main__':
    raise SystemExit(main())
