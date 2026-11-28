import hashlib
from pathlib import Path

import pytest

from app.agents.assessment import assess_request
from app.agents.planner import ChangePlan, validate_plan
from app.agents.policy_retrieval import PolicyIndex, load_rules
from app.agents.test_runner import UnsupportedTestRunner
from app.agents.workspace import WorkspaceError
from app.repository.versioned_index import build, verify
from app.retrieval.search import HybridRetriever


class FixtureEncoder:
    def dimension(self):
        return 2

    def encode(self, texts):
        return [[1, 0] for text in texts]


def test_portable_index_resolves_imports_inheritance_calls_tests_and_rejects_tampering(tmp_path):
    repo = tmp_path / 'repo'
    package = repo / 'pkg'
    package.mkdir(parents=True)
    (package / 'one.py').write_text('class Base:\n    pass\n\ndef helper():\n    return 1\n')
    (package / 'two.py').write_text('def helper():\n    return 2\n')
    (package / 'app.py').write_text('from .one import Base, helper as named\n\nclass Child(Base):\n    pass\n\n'
                                    'def target():\n    named()\n    unknown()\n')
    (repo / 'test_app.py').write_text('from pkg.app import target\n\ndef test_target():\n    target()\n')
    heldout = repo / 'heldout'
    heldout.mkdir()
    (heldout / 'test_secret.py').write_text('def test_hidden(): pass\n')
    index = build(repo, tmp_path / 'index', source_prefix='', embedder=FixtureEncoder())
    with pytest.raises(WorkspaceError):
        verify(repo, index)
    manifest = verify(repo, index, allow_fixture=True)
    assert 'heldout/test_secret.py' not in manifest['source_sha256']
    search = HybridRetriever(index / 'embeddings.json', index / 'chunks.json', index / 'graph.json')
    edges = search.graph_edges
    seeds = {c['qualified_name']: cid for cid, c in search.chunks.items()}
    assert any(e['relationship'] == 'CALLS' and e['source'] == seeds['pkg.app.target'] and
               e['target'] == seeds['pkg.one.helper'] for e in edges)
    assert any(e['relationship'] == 'IMPORTS' and e['target'] == seeds['pkg.one.Base'] for e in edges)
    assert any(e['relationship'] == 'INHERITS_FROM' and e['target'] == seeds['pkg.one.Base'] for e in edges)
    tests = search.context.find_related_tests(seeds['pkg.app.target'])
    assert [t['name'] for t in tests] == ['test_target']
    assert any(e['resolution'] == 'unresolved' and e['target'].endswith(':unknown') for e in edges)
    a = search.search([1, 0], 'pkg.app.target', vector_top_k=20, top_k=5)
    assert a == search.search([1, 0], 'pkg.app.target', vector_top_k=20, top_k=5)
    chosen = next(row for row in a if row['chunk_id'] == seeds['pkg.app.target'])
    assert {'lexical', 'vector'} <= set(chosen['origins'])
    assert chosen['vector_score'] == 1
    (package / 'app.py').write_text('def different(): pass\n')
    with pytest.raises(WorkspaceError, match='snapshot'):
        verify(repo, index, allow_fixture=True)


def test_policy_rank_authority_conflict_abstention_and_source_identity(tmp_path):
    path = tmp_path / 'policy.md'
    path.write_text('# Editorial\nAP-1. Correct a docstring without changing behavior.\n')
    conflicting = tmp_path / 'peer.md'
    conflicting.write_text('# Editorial\nAP-1. Never correct a docstring.\n')
    scopes = {'AP-1': ('editorial',)}
    rules = [*load_rules(path, authority=2, version=1, scopes=scopes),
             *load_rules(conflicting, authority=1, version=5, scopes=scopes)]
    index = PolicyIndex(rules)
    assert index.select('Chocolate recipes for dessert')['evidence'] == []
    assert not index.select('AP-1 docstring corrections')['conflicts']
    assert index.select('docstring corrections behavior')['applicable'] == []
    rule, = index.select('docstring corrections behavior', scopes=['editorial'])['applicable']
    assert rule.source_sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    conflict = PolicyIndex([rules[0], *load_rules(conflicting, authority=2, version=1, scopes=scopes)])
    assert conflict.select('AP-1')['conflicts'] == ['AP-1']
    assert conflict.retrieve_policy('AP-1') == []


def test_unseen_editorial_assessment_uses_citations_and_retains_risk_gate(tmp_path):
    path = tmp_path / 'policy.md'
    path.write_text('AP-1. Edit a docstring with no changes in behavior. Verify the edit.\n')
    index = PolicyIndex(load_rules(path, authority=1, version=1, scopes={'AP-1': ('editorial',)}))
    evidence = {'citation_records': {'pkg.py:L1-3': {'name': 'size', 'file_path': 'pkg.py',
                  'chunk_type': 'function', 'source': 'def size():\n    """Old docstring wording."""\n    return 3'}}}
    task, record = assess_request('Fix size docstring behavior wording: "Old docstring wording." to "New wording."', evidence, index)
    assert task.risk == 'low' and record['target_symbols'] == ['size']
    assert task.target_files == ['pkg.py'] and task.policy_status == 'applicable'
    task, _ = assess_request('Delete authentication from size.', evidence, index)
    assert task.risk == 'high'


def test_bad_executable_plan_and_unsupported_testing():
    plan = ChangePlan(task_summary=' ', affected_files=[], steps=[
        {'id': ' ', 'description': '', 'acceptance_criteria': 'check'}], tests={})
    result = validate_plan(plan, {}, [])
    assert not result.valid
    assert {'task_summary', 'grounding', 'steps'} <= {error.category for error in result.errors}
    assert UnsupportedTestRunner().run({'danger.py': b'anything'}, ['dummy']).status == 'unsupported_isolation'
