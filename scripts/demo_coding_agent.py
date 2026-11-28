"""Run one real fast patch or deterministic planned, blocked, and scope demos."""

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
from app.api import create_repository_qa_service
from app.llm.config import DEFAULT_CLOUDFLARE_MODEL, configured_model, load_local_environment
from scripts.demo_adaptive_workflow import CORPUS, FAST_REQUEST, PLANNED_REQUEST, FixtureModel, editorial_assessment, planned_assessment


class EditFixture:
    def __init__(self, case):
        self.case = case

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        if self.case == 'D':
            return {'edits': [{'path': 'src/requests/utils.py', 'old': 'import', 'new': 'from'}]}
        # Example fixture replacements exercise the interface. These are not behavioral test results.
        old_header = r'''return params["charset"].strip("'\"")'''
        return {'edits': [
            {'path': 'src/requests/utils.py', 'step_id': 'S1',
             'old': old_header,
             'new': old_header.replace('return ', 'charset = ') + '\n        if charset.lower() == "iso8859-1":\n'
                    '            return "ISO-8859-1"\n        return charset'},
            {'path': 'src/requests/models.py', 'step_id': 'S1',
             'old': 'content = str(self.content, encoding or "utf-8", errors="replace")',
             'new': 'if encoding and encoding.lower() == "iso8859-1":\n                encoding = "ISO-8859-1"\n'
                    '            content = str(self.content, encoding or "utf-8", errors="replace")'},
        ]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', required=True, choices=('A', 'B', 'C', 'D'))
    parser.add_argument('--output-dir', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    case = args.case
    load_local_environment()
    artifact_name = {'A': 'P4_FAST_PATH', 'B': 'P4_PLANNED_PATH'}.get(case)
    output = args.output_dir / f'{artifact_name}_OUTPUT.json' if artifact_name else None
    patch_file = args.output_dir / f'{artifact_name}.patch' if artifact_name else None
    if artifact_name and (not args.output_dir.is_dir() or output.exists() or patch_file.exists()):
        print('Use an existing directory with unused artifact names.')
        return 1
    if case == 'A' and configured_model() != f'cloudflare:{DEFAULT_CLOUDFLARE_MODEL}':
        print('Case A requires the Cloudflare Gemma 4 provider.')
        return 1
    corpus = 'demo-corpus/redirect' if case == 'C' else CORPUS
    service = create_repository_qa_service(knowledge_agent=create_knowledge_agent(corpus),
                                           planner_model=FixtureModel() if case == 'B' else None)
    agent = CodingAgent(model=EditFixture(case) if case in ('B', 'D') else None,
                        max_attempts=1 if case == 'D' else 3)
    request, task, hints, extra = FAST_REQUEST, editorial_assessment(), 'HTTPAdapter cert_verify', {}
    if case == 'B':
        request, task, hints = PLANNED_REQUEST, planned_assessment(), 'get_encoding_from_headers Response text'
    elif case == 'C':
        saved = json.loads((ROOT / 'P3_REVIEWED_LIVE_OUTPUT.json').read_text(encoding='utf-8'))
        recorded = saved['result']
        criteria = '\n'.join(step['acceptance_criteria'] for step in recorded['plan']['steps'])
        if recorded['semantic_review_verdict'] != 'uncertain' or '_next' not in criteria or 'PreparedRequest' not in criteria:
            print('The archived redirect blocker could not be verified.')
            return 1
        request, hints = saved['query'], 'Session resolve_redirects test_auth_is_stripped_on_http_downgrade'
        task = TaskAssessment(source='Recorded independent redirect review', scope='Block forbidden downgrade redirects.',
                              target_files=['src/requests/sessions.py', 'tests/test_requests.py'], kind='feature',
                              dependencies='cross_file', test_scope='integration', risk='high', risk_factors=['security'],
                              policy_status='applicable', policy_source='demo-corpus/redirect/redirect-security-policy.md',
                              policy_markers=['RS-1.', 'RS-2.', 'RS-3.'], policy_scope_reason='Redirect transport rules apply.',
                              acceptance_criteria=['No forbidden dispatch or sendable next request.'],
                              required_checks=['Instrument local transport dispatch.'])
        extra = {'previous_outputs': recorded, 'known_blockers': [Blocker(code='known_policy_violation',
                 detail='The archived plan leaves a blocked HTTP PreparedRequest sendable through _next.',
                 source='P3_SEMANTIC_REVIEW_REPORT.md')]}
    result = service.orchestrator.run(request, adaptive=task, coding_agent=agent, repository_hints=hints, **extra)['result']
    coding = result['coding'] or {}
    print(json.dumps({'case': case, 'mode': {'A': 'live coding', 'B': 'simulated planner, review, and coding',
                                          'C': 'archived blocker, no coding', 'D': 'simulated coding'}[case],
                      'path': result['decision']['execution_path'], 'planner_calls': (result['planner'] or {}).get('attempts', 0),
                      'coding_attempts': coding.get('attempts', 0), 'ready_for_p5': coding.get('ready_for_p5', False),
                      'errors': coding.get('errors', []), 'blocking_issues': coding.get('blocking_issues') or result['decision']['blocking_issues'],
                      'scope_expansion_requested': coding.get('scope_expansion_requested', []),
                      'provider_calls': coding.get('provider_calls', []), 'patch_sha256': coding.get('patch_sha256')}, indent=2))
    if case == 'C':
        return 0 if result['escalation'] and result['coding'] is None else 1
    if case == 'D':
        return 0 if not coding.get('patch') and coding.get('scope_expansion_requested') == ['src/requests/utils.py'] else 1
    if not coding.get('ready_for_p5'):
        return 1
    with patch_file.open('xb') as stream:
        stream.write(coding['patch'].encode('utf-8'))
    with output.open('x', encoding='utf-8') as stream:
        json.dump({'case': case, 'simulated': case == 'B', 'decision': result['decision'],
                   'human_decision_status': result['human_decision_status'], 'planner': result['planner'],
                   'handoff': result['handoff'], 'coding': coding}, stream, indent=2, ensure_ascii=False)
        stream.write('\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
