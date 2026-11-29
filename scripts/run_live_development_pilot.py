"""Run one append-only development pilot through the integrated live workflow."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.llm.cloudflare import redact_cloudflare_secrets
from app.llm.config import load_local_environment
from app.workflows import engine
from app.workflows.workspace import ROOT, Workspace


CASES = {
    'A': {
        'repository': 'requests',
        'text': ('CHANGE_REQUEST: In src/requests/adapters.py, improve the '
                 'HTTPAdapter.cert_verify docstring. Correct its opening to '
                 '"Verify an SSL certificate." and clarify that this method is '
                 'intended for subclasses, not direct user calls. Preserve the method body and runtime behavior.'),
    },
    'B': {
        'repository': 'click',
        'text': ('CHANGE_REQUEST: In src/click/core.py, correct the Context class '
                 'docstring sentence "A context can be used as context manager" to '
                 '"A context can be used as a context manager". Preserve executable behavior.'),
    },
    'C': {
        'repository': 'requests',
        'text': ('CHANGE_REQUEST: Coordinate src/requests/adapters.py HTTPAdapter.cert_verify '
                 'and src/requests/_internal_utils.py unicode_is_ascii. Correct the SSL '
                 'certificate docstring article and make the ASCII predicate return False '
                 'for non-string input while preserving valid string results. Plan the '
                 'cross-file change, then check both behaviors in isolation.'),
    },
    'D': {
        'repository': 'click',
        'text': ('CHANGE_REQUEST: Add the explicitly authorized new file '
                 'src/click/context_notes.py containing a small helper that returns '
                 'the Context docstring opening sentence. Keep existing Click behavior '
                 'unchanged and verify the new helper in Docker.'),
    },
    'E': {
        'repository': 'requests',
        'text': ('CHANGE_REQUEST: Update src/requests/_internal_utils.py unicode_is_ascii '
                 'so bytes and None return False, while ASCII strings remain True and '
                 'non-ASCII strings remain False. If a trusted regression fails, perform '
                 'one bounded repair from the observed feedback and retest.'),
    },
    'F': {
        'repository': 'click',
        'text': ('CHANGE_REQUEST: Make the Click command output shorter across the '
                 'application. The target command and fields to preserve have not been specified.'),
    },
}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in CASES:
        raise SystemExit(f"Choose one case from {', '.join(CASES)}")
    case = sys.argv[1]
    target = ROOT / f'evaluation/development_live_case_{case}_2026-11-29.json'
    if target.exists():
        raise SystemExit(f'{target} already exists; preserve the first attempt.')
    load_local_environment()
    spec = CASES[case]
    snapshot = Workspace(spec['repository']).snapshot()['snapshot_id']
    events = []
    started = perf_counter()
    record = {'case': case, 'provenance': 'live Cloudflare provider; development only',
              'started_utc': datetime.now(timezone.utc).isoformat(),
              'request': spec['text'], 'repository': spec['repository'], 'snapshot_id': snapshot}
    try:
        record['result'] = engine.execute({**spec, 'template': None, 'plan': False,
                                           'snapshot_id': snapshot},
                                          lambda state, message: events.append({'state': state, 'message': message}))
    except Exception as error:
        record['exception'] = {'type': type(error).__name__, 'message': str(error)}
    record['events'] = events
    record['elapsed_ms'] = round((perf_counter() - started) * 1000, 1)
    # Provider diagnostics and errors must never persist local credentials.
    clean = json.loads(redact_cloudflare_secrets(json.dumps(record, ensure_ascii=False)))
    with target.open('x', encoding='utf-8') as output:
        json.dump(clean, output, indent=2, ensure_ascii=False)
    result = clean.get('result') or {}
    print(json.dumps({'path': str(target), 'exception': clean.get('exception'),
                      'route': (result.get('decision') or {}).get('execution_path'),
                      'coding': (result.get('coding') or {}).get('status'),
                      'testing': (result.get('testing') or {}).get('status'),
                      'elapsed_ms': clean['elapsed_ms']}))


if __name__ == '__main__':
    main()
