"""Benign reviewed Requests baseline/patched Docker smoke."""
import json
from pathlib import Path
from app.agents.docker_runner import DockerTestRunner
from app.agents.workspace import safe_file
from verification.docker_profile import DockerProfile

root = Path('repositories/requests').resolve()
target = 'src/requests/adapters.py'
source = safe_file(root, target).read_bytes()
old = b'Verify a SSL certificate.'
new = b'Verify an SSL certificate.'
assert source.count(old) == 1
profile = DockerProfile('requests', root, [target])
base, patched = profile.prepare(root, {target: source}, {target: source.replace(old, new, 1)})
runner = DockerTestRunner(timeout=90)
before = runner.run(base, profile.required, trusted_profile=profile)
after = runner.run(patched, profile.required, trusted_profile=profile)
print(json.dumps({'baseline': before.model_dump(), 'patched': after.model_dump()}, indent=2))
assert before.status == after.status == 'completed'
acceptance = 'tests/test_p5_acceptance.py::test_cert_verify_docstring'
regression = 'tests/test_adapters.py::test_request_url_handles_leading_path_separators'
assert before.outcomes[acceptance]['status'] == 'failed'
assert after.outcomes[acceptance]['status'] == 'passed'
assert before.outcomes[regression]['status'] == after.outcomes[regression]['status'] == 'passed'
