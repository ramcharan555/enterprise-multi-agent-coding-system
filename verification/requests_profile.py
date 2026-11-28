"""Pinned Requests profile for the trusted-host demonstration, not a general sandbox."""

from pathlib import Path

from app.agents.coding_agent import _fingerprint
from app.agents.testing_agent import Check
from app.agents.workspace import WorkspaceError, digest, safe_file


DOC = 'src/requests/adapters.py'
ASCII = 'src/requests/_internal_utils.py'
DOC_OLD = 'Verify a SSL certificate.'
DOC_NEW = 'Verify an SSL certificate.'
ASCII_OLD = '    assert isinstance(u_string, str)\n    try:\n        u_string.encode("ascii")\n        return True'
ASCII_GOOD = '    if not isinstance(u_string, str):\n        return False\n    try:\n        u_string.encode("ascii")\n        return True'
ASCII_BAD = ASCII_GOOD.replace('return True', 'return False')
PIN = 'aa7ed16a2ec1b52a833a8fe768cf9c04be482fa6ae366ab6aff4c09276cb5ca4'
HELPERS = ['tests/__init__.py', 'tests/compat.py', 'tests/test_adapters.py', 'tests/test_utils.py']
CHECKS = 'tests/test_p5_acceptance.py::'
ADAPTER_TEST = 'tests/test_adapters.py::test_request_url_handles_leading_path_separators'
ASCII_TEST = 'tests/test_utils.py::test_unicode_is_ascii'


def _normalize(data):
    return data.replace(b'\r\n', b'\n')


def _manifest(files):
    return _fingerprint({p: digest(_normalize(b)) for p, b in files.items()})


class RequestsProfile:
    def __init__(self, case):
        doc = case in ('A', 'D', 'F')
        self.policy_file = Path(__file__).resolve().parents[1] / (
            'demo-corpus/adaptive/change-policy.md' if doc else 'demo-corpus/testing/verification-policy.md')
        self.expected_criterion = ('The article becomes “an”; technical meaning and executable behavior are unchanged.'
                                   if doc else 'Non-string inputs return False; ASCII and non-ASCII string results stay unchanged.')
        self.target = DOC if doc else ASCII
        self.variants = [(DOC_OLD, DOC_NEW)] if doc else [(ASCII_OLD, ASCII_GOOD), (ASCII_OLD, ASCII_BAD)]
        self.checks = [Check(ADAPTER_TEST), Check(CHECKS + 'test_cert_verify_docstring', 'fail')] if doc else [
            Check(ASCII_TEST), Check(CHECKS + 'test_non_string_is_not_ascii', 'fail')]
        self.policy_checks = {'AP-1.': [c.node for c in self.checks]} if doc else {'TP-1.': [c.node for c in self.checks]}
        self.checks.append(Check(CHECKS + 'test_no_credentials_in_child_environment'))
        if case == 'D':
            self.checks.append(Check(CHECKS + 'test_known_baseline_failure'))
        if case == 'F':
            self.checks = [Check(CHECKS + 'test_timeout_fixture')]
        self.available_tests = {check.node: check for check in self.checks}
        self.required = list(self.available_tests)
        self._approved = set()

    def prepare(self, root, original, patched):
        paths = [p.relative_to(root).as_posix() for p in (root / 'src' / 'requests').rglob('*.py')]
        base = {p: safe_file(root, p).read_bytes() for p in [*paths, *HELPERS]}
        if _manifest(base) != PIN or not original or any(base.get(p) != b for p, b in original.items()):
            raise WorkspaceError('The trusted Requests test or product source pin is stale.')
        trusted_checks = Path(__file__).with_name('requests_checks.py').read_bytes()
        base['tests/test_p5_acceptance.py'] = trusted_checks
        self._approved = {_manifest(base)}
        for old, new in self.variants:
            text = _normalize(base[self.target]).decode('utf-8')
            if text.count(old) != 1:
                raise WorkspaceError('A reviewed test profile transformation is no longer applicable.')
            changed = text.replace(old, new, 1).encode('utf-8')
            self._approved.add(_manifest({**base, self.target: changed}))
        return base, {**base, **patched}

    def permits_execution(self, files):
        return _manifest(files) in self._approved

    def verify_requirements(self, coding):
        rule = (coding.enterprise_constraints or [{}])[0]
        prefix = next(iter(self.policy_checks))
        original = next(line for line in self.policy_file.read_text(encoding='utf-8').splitlines() if line.startswith(prefix))
        if (set(coding.source_files_sha256) != {self.target} or coding.acceptance_criteria != [self.expected_criterion]
                or len(coding.enterprise_constraints) != 1 or rule.get('rule') != original
                or Path(rule.get('source', '')).resolve() != self.policy_file):
            raise WorkspaceError('The trusted test profile does not cover the recorded task and original policy.')
