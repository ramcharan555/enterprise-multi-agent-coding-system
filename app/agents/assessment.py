"""Build conservative adaptive assessments from actual retrieved evidence."""

import re

from app.agents.decision_engine import TaskAssessment


EDITORIAL = re.compile(r'\b(?:docstring|documentation wording)\b', re.I)
CHANGE = re.compile(r'\b(?:replace|fix|correct|edit|change)\b', re.I)
DANGER = re.compile(r'\b(?:credentials?|authentication|authorization|security|downgrade|redirect|production|'
                    r'migration|password|secret|network|delete)\b', re.I)
QUOTED = re.compile(r'`([^`]+)`|"([^"]+)"|“([^”]+)”')


def assess_request(request, context, policies):
    records = context.get('citation_records', {})
    names = [(pointer, item) for pointer, item in records.items()
             if item.get('name') and re.search(rf'\b{re.escape(item["name"])}\b', request, re.I)
             and item.get('chunk_type') in ('method', 'function', 'class')]
    files = sorted({item['file_path'].replace('\\', '/') for _, item in names})
    symbols = sorted({item['name'] for _, item in names})
    quotes = [next(part for part in row if part) for row in QUOTED.findall(request)]
    paths_mentioned = set(re.findall(r'(?:[\w.-]+/)*[\w.-]+\.py\b', request))
    if paths_mentioned:
        names = [(pointer, item) for pointer, item in names if item['file_path'] in paths_mentioned]
        files = sorted({item['file_path'] for _, item in names})
        symbols = sorted({item['name'] for _, item in names})
    policy = policies.select(request, scopes=('editorial',) if EDITORIAL.search(request) else ())
    safe_editorial = (EDITORIAL.search(request) and CHANGE.search(request) and not DANGER.search(request)
                      and len(files) == len(symbols) == 1 and len(quotes) == 2 and quotes[0] != quotes[1]
                      and any(quotes[0] in item.get('source', '') for _, item in names))
    applicable = policy['applicable']
    curated = [rule for rule in applicable if rule.id == 'AP-1']
    blockers = [f'Conflicting authoritative versions of {name} need resolution.' for name in policy['conflicts']]
    if safe_editorial and len(curated) == len(applicable) == 1 and not blockers:
        rule = curated[0]
        assessment = TaskAssessment(
            source='Deterministic exact editorial request assessment', scope=f'Docstring-only edit to {symbols[0]}.',
            target_files=files, kind='editorial', dependencies='local', test_scope='targeted',
            risk='low', policy_status='applicable', policy_source=rule.source, policy_markers=[rule.id + '.'],
            policy_scope_reason='Named symbol, exact text and scoped editorial policy were found in retrieved evidence.',
            acceptance_criteria=[f'Replace {quotes[0]!r} with {quotes[1]!r} in the named docstring. Preserve executable behavior.'],
            required_checks=['Verify exact replacement, Python syntax and a documentation-only AST change.'],
        )
    else:
        assessment = TaskAssessment(
            source='Conservative repository and policy assessment', target_files=files,
            risk='high' if DANGER.search(request) else 'unknown',
            policy_conflicts=blockers,
            ambiguous_requirements=['Scope, compatibility expectations or independent verification are not established.'],
        )
    record = {**assessment.model_dump(), 'target_symbols': symbols,
              'repository_evidence': [p for p, _ in names],
              'candidate_policy_ids': [r.id for r in policy['evidence']]}
    return assessment, record
