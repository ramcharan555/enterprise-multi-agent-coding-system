"""Reviewed repository snapshots and test inventories for Docker execution."""
import json
from pathlib import Path

from app.agents.testing_agent import Check
from app.agents.workspace import WorkspaceError, digest, safe_file, safe_new_file

CASES = {
    'requests': {
        'source': 'src/requests',
        'helpers': ('tests/__init__.py', 'tests/compat.py', 'tests/conftest.py'),
        'tests': {
            'src/requests/adapters.py': 'tests/test_adapters.py::test_request_url_handles_leading_path_separators',
            'src/requests/_internal_utils.py': 'tests/test_utils.py::test_unicode_is_ascii',
        },
    },
    'click': {
        'source': 'src/click',
        'helpers': ('tests/conftest.py',),
        'tests': {
            'src/click/core.py': 'tests/test_basic.py::test_basic_functionality',
            'src/click/testing.py': 'tests/test_basic.py::test_basic_functionality',
        },
    },
}

class DockerProfile:
    """Trusted test files, untrusted product bytes, no reference-patch matching."""

    requires_acceptance = True

    def __init__(self, repository, root, target_files, create_files=(), *, source_manifest='docker'):
        if repository not in CASES:
            raise WorkspaceError('No Docker execution profile for this repository.')
        self.repository = repository
        self.root = Path(root).resolve()
        self.targets = tuple(target_files)
        self.create_files = tuple(create_files)
        if source_manifest not in ('docker', 'versioned') or (source_manifest == 'versioned' and repository != 'click'):
            raise WorkspaceError('Unsupported Docker source manifest selection.')
        self.source_manifest = source_manifest
        cfg = CASES[repository]
        if not self.targets or any(path not in cfg['tests'] for path in self.targets):
            raise WorkspaceError('No reviewed offline test inventory for this change scope.')
        for name in self.create_files:
            if not name.startswith(cfg['source'] + '/') or not name.endswith('.py'):
                raise WorkspaceError('Create path is outside the package profile.')
            safe_new_file(self.root, name)
        self.available_tests = {node: Check(node) for node in dict.fromkeys(cfg['tests'][p] for p in self.targets)}
        if repository == 'requests':
            acceptance = ('tests/test_p5_acceptance.py::test_cert_verify_docstring'
                          if self.targets == ('src/requests/adapters.py',) else
                          'tests/test_p5_acceptance.py::test_non_string_is_not_ascii')
            self.available_tests[acceptance] = Check(acceptance, 'fail')
        self.required = list(self.available_tests)
        self.policy_checks = ({'AP-1.': self.required, 'TP-1.': self.required}
                              if repository == 'requests' else {})
        self._approved = set()
        self._protected = {}
        self.generated_test = None
        self.generated_refs = set()
        self.generated_node = None

    def add_generated_test(self, proposal):
        if self.generated_test is not None or any(c.original == 'fail' for c in self.available_tests.values()):
            raise WorkspaceError('An acceptance test is already bound to this profile.')
        node = f'tests/test_p5_generated.py::{proposal.test_id}'
        self.generated_test = proposal.code.encode('utf-8')
        self.generated_refs = set(proposal.evidence_refs)
        self.generated_node = node
        self.available_tests[node] = Check(node, 'fail', repair_feedback_allowed=False)
        self.required.append(node)

    def verify_requirements(self, coding):
        if self.generated_node is None:
            return
        for rule in coding.enterprise_constraints:
            if rule['source'] in self.generated_refs:
                self.policy_checks[rule['rule'].split()[0]] = [self.generated_node]

    def prepare(self, root, original, patched):
        if (Path(root).resolve() != self.root or set(original) != set(self.targets)
                or set(patched) != (set(self.targets) | set(self.create_files))):
            raise WorkspaceError('Docker profile scope and P4 handoff differ.')
        cfg = CASES[self.repository]
        source_dir = self.root / cfg['source']
        names = [p.relative_to(self.root).as_posix() for p in source_dir.rglob('*.py')]
        test_files = {node.split('::')[0] for node in self.available_tests}
        names.extend([*cfg['helpers'], *test_files])
        names = [name for name in names if name not in ('tests/test_p5_acceptance.py', 'tests/test_p5_generated.py')]
        base = {name: safe_file(self.root, name).read_bytes() for name in names}
        if self.source_manifest == 'versioned':
            reviewed = json.loads((Path(__file__).parents[1] / 'data/click-v2/manifest.json').read_text())['source_sha256']
        else:
            reviewed = json.loads((Path(__file__).parent / 'docker' / 'source_manifest.json').read_text())[self.repository]
        if any(digest(data) != reviewed.get(name) for name, data in base.items()):
            raise WorkspaceError('Docker source or trusted test bytes differ from the reviewed manifest.')
        if self.repository == 'requests':
            base['tests/test_p5_acceptance.py'] = Path(__file__).with_name('requests_checks.py').read_bytes()
        if self.generated_test is not None:
            base['tests/test_p5_generated.py'] = self.generated_test
        if any(base.get(name) != data for name, data in original.items()):
            raise WorkspaceError('Original source differs from the reviewed repository snapshot.')
        for name in test_files | set(cfg['helpers']):
            self._protected[name] = digest(base[name])
        after = {**base, **patched}
        self._approved = {self._identity(base), self._identity(after)}
        return base, after

    def _identity(self, files):
        return digest(b''.join(name.encode() + b'\0' + digest(files[name]).encode()
                               for name in sorted(files)))

    def permits_execution(self, files):
        try:
            return (self._identity(files) in self._approved
                    and all(digest(files[name]) == value for name, value in self._protected.items()))
        except (KeyError, TypeError):
            return False
