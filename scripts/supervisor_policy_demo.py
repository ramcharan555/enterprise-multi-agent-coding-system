"""Print locally retrieved original demonstration-policy evidence."""

from pathlib import Path

from app.agents.policy_retrieval import PolicyIndex, load_rules
from app.workflows.workspace import POLICIES, ROOT


QUERY = 'Correct the cert_verify docstring article without changing executable behavior under AP-1.'
SCOPES = {
    'AP-1': ('editorial',), 'AP-2': ('decoding',), 'TP-1': ('ascii',),
    'RS-1': ('redirect',), 'RS-2': ('redirect',), 'RS-3': ('redirect',),
}


def main():
    rules = [rule for path in POLICIES.values()
             for rule in load_rules(ROOT / path, authority=1, version=1, scopes=SCOPES)]
    selected = PolicyIndex(rules, mode='lexical').select(QUERY, scopes=('editorial',))
    print('Query:', QUERY)
    for rule in selected['applicable']:
        print('ID:', rule.id)
        print('Source:', Path(rule.source).relative_to(ROOT).as_posix())
        print('Source SHA-256:', rule.source_sha256)
        print('Section:', rule.section)
        print('Original rule:', rule.rule)
    print('Conflicts:', selected['conflicts'])


if __name__ == '__main__':
    main()
