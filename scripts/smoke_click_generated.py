"""Handwritten Click acceptance smoke for generated-test execution path."""
import json
from pathlib import Path
from types import SimpleNamespace

from app.agents.docker_runner import DockerTestRunner
from app.agents.workspace import safe_file
from verification.docker_profile import DockerProfile

root = Path('repositories/click-8.1.8').resolve()
target = 'src/click/core.py'
source = safe_file(root, target).read_bytes()
old = b'The context is a special internal object'
new = b'A context is a special internal object'
assert source.count(old) == 1
profile = DockerProfile('click', root, [target])
profile.add_generated_test(SimpleNamespace(
    test_id='test_context_docstring_article',
    code='import click\n\ndef test_context_docstring_article():\n    assert click.Context.__doc__.startswith("A context is a special internal object")\n',
))
base, patched = profile.prepare(root, {target: source}, {target: source.replace(old, new, 1)})
runner = DockerTestRunner(timeout=30)
before = runner.run(base, profile.required, trusted_profile=profile)
after = runner.run(patched, profile.required, trusted_profile=profile)
node = 'tests/test_p5_generated.py::test_context_docstring_article'
print(json.dumps({'baseline': before.status, 'baseline_outcomes': before.outcomes,
                  'patched': after.status, 'patched_outcomes': after.outcomes,
                  'environment_equal': before.environment == after.environment,
                  'errors': [before.stderr, after.stderr]}, indent=2))
assert before.status == after.status == 'completed'
assert before.outcomes[node]['status'] == 'failed'
assert after.outcomes[node]['status'] == 'passed'
assert before.environment == after.environment
