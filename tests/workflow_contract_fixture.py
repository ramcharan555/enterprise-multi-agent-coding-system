"""Synthetic API contract data. This is not a historical or model run."""

from app.agents.workspace import digest, git_patch
from app.workflows.workspace import VENDOR, canonical_hash


def fast_result():
    path = 'src/requests/adapters.py'
    source = (VENDOR / path).read_bytes()
    old = b'Verify a SSL certificate.'
    new = b'Verify an SSL certificate.'
    if source.count(old) != 1:
        raise AssertionError('The contract fixture source changed.')
    patched = source.replace(old, new, 1)
    patch = git_patch({path: source}, {path: patched})
    source_hashes = {path: digest(source)}
    handoff = 'synthetic-api-contract-handoff'
    source_id = canonical_hash(source_hashes)
    patch_id = digest(patch)
    return {
        'synthetic_fixture': True,
        'decision': {'execution_path': 'fast', 'blocking_issues': []},
        'coding': {
            'ready_for_p5': True, 'scope_validation_passed': True,
            'source_files_sha256': source_hashes, 'source_fingerprint': source_id,
            'patched_fingerprint': canonical_hash({path: digest(patched)}),
            'handoff_fingerprint': handoff, 'patch_sha256': patch_id,
        },
        'testing': {
            'status': 'passed', 'eligible_for_completion': True,
            'human_escalation_required': False, 'final_patch': patch.decode('utf-8'),
            'patch_sha256': patch_id, 'source_fingerprint': source_id,
            'patched_fingerprint': canonical_hash({path: digest(patched)}),
            'handoff_fingerprint': handoff, 'baseline': {'status': 'completed'},
            'patched': {'status': 'completed'}, 'policy_verification': [],
        },
    }


def planned_result():
    return {
        'synthetic_fixture': True,
        'decision': {'execution_path': 'planned', 'blocking_issues': []},
        'planner': {'valid': True, 'attempts': 1},
        'escalation': {'stage': 'testing', 'blocking_issues': [
            'Synthetic contract fixture has no P5 execution.']},
    }
