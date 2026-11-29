"""One simulated-provider Click application smoke with real retrieval and Docker P5."""

import json
import sys
from pathlib import Path

from app.agents.coding_agent import EditProposal
from app.agents.testing_agent import TestProposal
from app.workflows import engine
from app.workflows.workspace import ROOT, Workspace


REQUEST = (
    'CHANGE_REQUEST: In src/click/core.py, correct the Context docstring by replacing '
    '"The context is a special internal object" with "A context is a special internal object". '
    'Preserve executable behavior.'
)


class SyntheticModel:
    """Deterministic integration fixture, never a claimed Gemma call."""

    model = 'synthetic-click-integration-fixture'

    def __init__(self):
        self.calls = []
        self.call_limit = 6
        self.schema = None

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, prompt):
        self.calls.append({'phase': self.schema.__name__, 'synthetic': True})
        if self.schema is EditProposal:
            return {'edits': [{
                'path': 'src/click/core.py', 'action': 'modify',
                'old': 'The context is a special internal object',
                'new': 'A context is a special internal object',
            }]}
        if self.schema is TestProposal:
            context = json.loads(prompt.split('\n', 1)[1])
            return {
                'test_id': 'test_context_docstring_article',
                'target_behavior': 'Context docstring starts with the corrected article.',
                'evidence_refs': context['evidence'][:1] + [rule['source'] for rule in context['rules']],
                'acceptance_criterion': context['criteria'][0],
                'expected_original': 'fail', 'expected_patched': 'pass',
                'code': ('import click\n\n'
                         'def test_context_docstring_article():\n'
                         '    assert click.Context.__doc__.startswith('
                         '"A context is a special internal object")\n'),
            }
        raise AssertionError('Unexpected model schema.')


def main():
    snapshot = Workspace('click').snapshot()
    model = SyntheticModel()
    original = engine.CloudflareChat.from_environment
    events = []
    engine.CloudflareChat.from_environment = lambda *args, **kwargs: model
    try:
        result = engine.execute({
            'text': REQUEST, 'template': None, 'plan': False,
            'repository': 'click', 'snapshot_id': snapshot['snapshot_id'],
        }, lambda state, message: events.append({'state': state, 'message': message}))
    finally:
        engine.CloudflareChat.from_environment = original
    record = {
        'provenance': 'synthetic model fixture; real retrieval, P4 validation and Docker execution',
        'repository': 'click', 'snapshot_id': snapshot['snapshot_id'],
        'request': REQUEST, 'model_calls': model.calls, 'events': events, 'result': result,
    }
    target = ROOT / (sys.argv[1] if len(sys.argv) > 1 else 'evaluation/development_click_application_smoke.json')
    if target.exists():
        raise RuntimeError('The Click application smoke artifact already exists; do not overwrite it.')
    target.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({
        'path': str(target), 'route': (result.get('decision') or {}).get('execution_path'),
        'coding': (result.get('coding') or {}).get('status'),
        'testing': (result.get('testing') or {}).get('status'),
        'baseline': ((result.get('testing') or {}).get('baseline') or {}).get('status'),
        'patched': ((result.get('testing') or {}).get('patched') or {}).get('status'),
    }))


if __name__ == '__main__':
    main()
