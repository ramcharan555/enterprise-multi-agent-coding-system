"""Run only labeled development retrieval and deterministic task assessment."""

import argparse
from collections import defaultdict
from dataclasses import replace
import json
from pathlib import Path

from app.agents.assessment import assess_request
from app.agents.planner import get_code_context
from app.agents.policy_retrieval import BGEEncoder, BGE_REVISION, PolicyIndex, load_rules
from app.api import create_repository_qa_service
from app.workflows.workspace import POLICIES, ROOT


REPOSITORIES = {'requests': ('repositories/requests', 'data/requests-v2'),
                'click': ('repositories/click-8.1.8', 'data/click-v2')}
SCOPES = {'AP-1': ('editorial',), 'AP-2': ('decoding',), 'TP-1': ('ascii',),
          **{f'RS-{key}': ('redirect',) for key in range(1, 4)}}


def run():
    cases = json.loads((ROOT / 'evaluation/development_pilot.json').read_text(encoding='utf-8'))
    rules = [rule for name in POLICIES.values()
             for rule in load_rules(ROOT / name, authority=1, version=1, scopes=SCOPES)]
    encoder = BGEEncoder(ROOT / '.workspace/models/hub')
    policy_runs, dev_rows = defaultdict(list), []
    modes = {mode: PolicyIndex(rules, mode=mode, encoder=None if mode == 'lexical' else encoder, threshold=0.60)
             for mode in ('lexical', 'semantic', 'hybrid')}
    for repo, (source, index) in REPOSITORIES.items():
        service = create_repository_qa_service(knowledge_agent=modes['hybrid'], repository=ROOT / source, index_dir=ROOT / index)
        toolkit = service.orchestrator.agents['location'].toolkit
        for case in (c for c in cases if c['repo'] == repo):
            code = get_code_context(case['request'], toolkit)
            task, evidence = assess_request(case['request'], code, modes['hybrid'])
            rows = code.get('citation_records', {}).values()
            hit = any(item['name'] == case['symbol'] and item['file_path'] == case['target'] for item in rows)
            dev_rows.append({'id': case['id'], 'repo': repo, 'symbol_and_file_hit': hit if case['target'] else None,
                             'assessment_risk': task.risk, 'assessed_files': task.target_files,
                             'assessed_symbols': evidence['target_symbols'], 'policy_status': task.policy_status})
            for mode, retriever in modes.items():
                outcome = retriever.select(case['policy_query'], scopes=case['policy_scope'])
                predicted, expected = {r.id for r in outcome['applicable']}, set(case['policy_ids'])
                policy_runs[mode].append({'id': case['id'], 'expected': sorted(expected), 'applicable': sorted(predicted),
                                          'retrieved': [r.id for r in outcome['evidence']],
                                          'tp': len(predicted & expected), 'fp': len(predicted - expected),
                                          'fn': len(expected - predicted)})
        del service, toolkit
    metrics = {}
    for mode, rows in policy_runs.items():
        tp, fp, fn = [sum(row[k] for row in rows) for k in ('tp', 'fp', 'fn')]
        metrics[mode] = {'precision': tp / (tp + fp) if tp + fp else None, 'recall': tp / (tp + fn),
                         'decisions': rows}
    editorial = next(r for r in rules if r.id == 'AP-1')
    peer = replace(editorial, source='development-only conflicting fixture',
                   rule='AP-1. Never modify docstring wording.', source_sha256='development fixture')
    conflict = PolicyIndex([editorial, peer]).select('AP-1 docstring wording', scopes=['editorial'])
    calibration = []
    for threshold in (0.55, 0.60, 0.65, 0.70):
        catalog = PolicyIndex(rules, mode='semantic', encoder=encoder, threshold=threshold)
        expected_pairs, candidate_pairs, applicable_pairs = set(), set(), set()
        for case in cases:
            label = case['id']
            selected = catalog.select(case['policy_query'], scopes=case['policy_scope'])
            expected_pairs.update((label, rule) for rule in case['policy_ids'])
            candidate_pairs.update((label, r.id) for r in selected['evidence'])
            applicable_pairs.update((label, r.id) for r in selected['applicable'])
        calibration.append({'threshold': threshold, 'candidate_true': len(candidate_pairs & expected_pairs),
                            'candidate_extra': len(candidate_pairs - expected_pairs),
                            'applicable_true': len(applicable_pairs & expected_pairs),
                            'applicable_extra': len(applicable_pairs - expected_pairs),
                            'applicable_missed': len(expected_pairs - applicable_pairs)})
    return {'split': 'development', 'execution': 'real local retrieval; no model generation or test execution',
            'bge_revision': BGE_REVISION, 'semantic_threshold': 0.60,
            'policy_modes': metrics, 'threshold_calibration': calibration,
            'conflict_fixture': conflict['conflicts'], 'tasks': dev_rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    settings = parser.parse_args()
    result = run()
    with settings.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({'output': settings.output.as_posix(), 'tasks': len(result['tasks']),
                      'conflicts': result['conflict_fixture']}))
