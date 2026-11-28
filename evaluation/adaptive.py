"""Provisional routing fixture evaluation and optional observed-run metrics."""

import argparse
import json
from pathlib import Path

from app.agents.decision_engine import DecisionPolicy, TaskAssessment, decide


def ratio(number, denominator):
    return number / denominator if denominator else None


def evaluate(cases, observed=None):
    decisions = []
    for case in cases:
        # Fixture annotations supply intake and evidence status; no repository or model runs occur here.
        task = TaskAssessment(source='Evaluation fixture assessment', acceptance_criteria=['Meet the stated task scope.'],
                              required_checks=['Run task-specific regression tests.'], **case['assessment'])
        chosen = decide(case['request'], task, DecisionPolicy(), missing_evidence=case.get('missing_evidence', []))
        decisions.append((case, chosen))
    n = len(decisions)
    expected_plan = [(c, d) for c, d in decisions if c['expected_path'] == 'planned']
    expected_omit = [(c, d) for c, d in decisions if c['expected_path'] != 'planned']
    expected_escalate = [(c, d) for c, d in decisions if c['expect_escalation']]
    expected_proceed = [(c, d) for c, d in decisions if not c['expect_escalation']]
    report = {
        'fixture_count': n,
        'execution_path_accuracy': ratio(sum(c['expected_path'] == d.execution_path for c, d in decisions), n),
        'planner_selection_rate': ratio(sum(d.planner_required for _, d in decisions), n),
        'correct_planning_omission_rate': ratio(sum(not d.planner_required for _, d in expected_omit), len(expected_omit)),
        'missed_planning_rate': ratio(sum(not d.planner_required for _, d in expected_plan), len(expected_plan)),
        'unnecessary_planning_rate': ratio(sum(d.planner_required for _, d in expected_omit), len(expected_omit)),
        'human_escalation_rate': ratio(sum(d.human_intervention_required for _, d in decisions), n),
        'correct_escalation_rate': ratio(sum(d.human_intervention_required for _, d in expected_escalate), len(expected_escalate)),
        'missed_escalation_rate': ratio(sum(not d.human_intervention_required for _, d in expected_escalate), len(expected_escalate)),
        'unnecessary_escalation_rate': ratio(sum(d.human_intervention_required for _, d in expected_proceed), len(expected_proceed)),
        'cases': [{'id': c['id'], 'expected': c['expected_path'], 'actual': d.execution_path,
                   'expected_reason': c['reason']} for c, d in decisions],
    }
    rows = observed or []
    calls = [call for row in rows for call in row.get('provider_calls', [])]
    tokens = [call['token_usage']['total_tokens'] for call in calls if 'total_tokens' in call.get('token_usage', {})]
    latencies = [call['latency_ms'] for call in calls if call.get('latency_ms') is not None]
    audited = [row['policy_compliant'] for row in rows if type(row.get('policy_compliant')) is bool]
    report['observed'] = {'runs': len(rows),
                          'planner_invocation_rate': ratio(sum(row['planner_invoked'] is True for row in rows), len(rows)),
                          'token_total': sum(tokens) if tokens else None, 'calls_with_token_usage': len(tokens),
                          'provider_latency_ms_total': sum(latencies) if latencies else None,
                          'calls_with_latency': len(latencies), 'independently_audited_plans': len(audited),
                          'independent_policy_compliance_rate': ratio(sum(audited), len(audited))}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observed', type=Path, help='Optional JSON list of manually prepared observed runs')
    args = parser.parse_args()
    cases = json.loads(Path(__file__).with_name('adaptive_cases.json').read_text(encoding='utf-8'))
    observed = json.loads(args.observed.read_text(encoding='utf-8')) if args.observed else None
    print(json.dumps(evaluate(cases, observed), indent=2))


if __name__ == '__main__':
    main()
